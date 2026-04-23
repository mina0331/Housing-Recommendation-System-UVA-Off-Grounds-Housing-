(function () {
    const configNode = document.getElementById("browse-config");
    if (!configNode) {
        return;
    }

    const config = JSON.parse(configNode.textContent);
    const mapStatus = document.getElementById("map-status");
    const listingCount = document.getElementById("listing-count");
    const resultsTitle = document.getElementById("results-title");
    const resultsSummary = document.getElementById("results-summary");
    const resultsRoot = document.getElementById("browse-results");
    const emptyState = document.getElementById("browse-empty");

    const state = {
        allListings: [],
        filteredListings: [],
        geocodeCache: loadGeocodeCache(),
        geocodeQueue: [],
        geocodeQueued: new Set(),
        geocodeRunning: false,
        userLocation: null,
        markerLayer: null,
        userLayer: null,
        markersByAddress: new Map(),
        hasFitBounds: false,
        mapEnabled: typeof window.L !== "undefined",
    };
    const mapRetryLimit = 20;
    let map = null;

    const filterNodes = {
        search: document.getElementById("filter-search"),
        maxMonthly: document.getElementById("filter-max-monthly"),
        minBedrooms: document.getElementById("filter-min-bedrooms"),
        maxCampusDistance: document.getElementById("filter-max-campus-distance"),
        availableNow: document.getElementById("filter-available-now"),
        pets: document.getElementById("filter-pets"),
        parking: document.getElementById("filter-parking"),
        laundry: document.getElementById("filter-laundry"),
        furnished: document.getElementById("filter-furnished"),
        hideContactOnly: document.getElementById("filter-hide-contact-only"),
        sortBy: document.getElementById("sort-by"),
        useLocation: document.getElementById("use-location"),
        clearFilters: document.getElementById("clear-filters"),
    };

    attachEvents();
    fetchListings();
    maybeInitializeMap();

    function maybeInitializeMap(attempt = 0) {
        if (map) {
            return;
        }

        if (typeof window.L === "undefined") {
            state.mapEnabled = false;
            if (attempt === 0) {
                mapStatus.textContent = "Loading map...";
            } else if (attempt >= mapRetryLimit) {
                mapStatus.textContent = "Map unavailable right now, but listings can still load below.";
            } else {
                window.setTimeout(() => maybeInitializeMap(attempt + 1), 500);
            }
            return;
        }

        state.mapEnabled = true;

        const defaultCenter = [38.0356, -78.5034];
        map = L.map("listing-map", {
            zoomControl: true,
            scrollWheelZoom: true,
        }).setView(defaultCenter, 13);

        L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
            maxZoom: 19,
            attribution: "&copy; OpenStreetMap contributors",
        }).addTo(map);

        state.markerLayer = L.layerGroup().addTo(map);
        state.userLayer = L.layerGroup().addTo(map);
        renderMap(state.filteredListings);
    }

    function attachEvents() {
        Object.entries(filterNodes).forEach(([key, node]) => {
            if (!node || key === "useLocation" || key === "clearFilters") {
                return;
            }
            node.addEventListener("input", applyFilters);
            node.addEventListener("change", applyFilters);
        });

        filterNodes.useLocation.addEventListener("click", useUserLocation);
        filterNodes.clearFilters.addEventListener("click", clearFilters);

        resultsRoot.addEventListener("click", (event) => {
            const target = event.target;
            if (!(target instanceof HTMLElement)) {
                return;
            }

            const mapButton = target.closest("[data-find-on-map]");
            if (mapButton) {
                const address = mapButton.getAttribute("data-address");
                focusAddressOnMap(address);
            }
        });
    }

    async function fetchListings() {
        try {
            resultsSummary.textContent = "Loading listings...";
            const response = await fetch(config.apiUrl);
            const payload = await response.json();

            if (!response.ok || payload.status !== "ok") {
                throw new Error(payload.message || "Could not load listings.");
            }

            state.allListings = payload.listings.map(normalizeListing);
            listingCount.textContent = String(state.allListings.length);
            applyFilters();
        } catch (error) {
            listingCount.textContent = "Unavailable";
            resultsSummary.textContent = "Could not load listings.";
            mapStatus.textContent = error.message || "Could not load listings.";
        }
    }

    function normalizeListing(listing) {
        const hasCachedAddress = listing.address && Object.prototype.hasOwnProperty.call(state.geocodeCache, listing.address);
        const addressCache = hasCachedAddress ? state.geocodeCache[listing.address] : null;
        const normalized = {
            ...listing,
            searchText: `${listing.property_name || ""} ${listing.address || ""} ${listing.housing_type || ""}`.toLowerCase(),
            userDistanceMiles: null,
            latitude: listing.latitude ?? addressCache?.lat ?? null,
            longitude: listing.longitude ?? addressCache?.lng ?? null,
        };

        if (state.userLocation && normalized.latitude !== null && normalized.longitude !== null) {
            normalized.userDistanceMiles = haversineMiles(
                state.userLocation.lat,
                state.userLocation.lng,
                normalized.latitude,
                normalized.longitude,
            );
        }

        return normalized;
    }

    function currentFilters() {
        return {
            search: filterNodes.search.value.trim().toLowerCase(),
            maxMonthly: numberOrNull(filterNodes.maxMonthly.value),
            minBedrooms: numberOrNull(filterNodes.minBedrooms.value),
            maxCampusDistance: numberOrNull(filterNodes.maxCampusDistance.value),
            availableNow: filterNodes.availableNow.checked,
            pets: filterNodes.pets.checked,
            parking: filterNodes.parking.checked,
            laundry: filterNodes.laundry.checked,
            furnished: filterNodes.furnished.checked,
            hideContactOnly: filterNodes.hideContactOnly.checked,
            sortBy: filterNodes.sortBy.value,
        };
    }

    function applyFilters() {
        const filters = currentFilters();
        const filtered = state.allListings.filter((listing) => matchesFilters(listing, filters));
        filtered.sort((left, right) => compareListings(left, right, filters.sortBy));
        state.filteredListings = filtered;

        renderResults(filtered);
        renderMap(filtered);
        queueGeocoding(filtered);
    }

    function matchesFilters(listing, filters) {
        if (filters.search && !listing.searchText.includes(filters.search)) {
            return false;
        }
        if (filters.maxMonthly !== null) {
            const monthly = listing.total_monthly_cost ?? listing.price;
            if (monthly === null || monthly > filters.maxMonthly) {
                return false;
            }
        }
        if (filters.minBedrooms !== null && (listing.bedrooms === null || listing.bedrooms < filters.minBedrooms)) {
            return false;
        }
        if (filters.maxCampusDistance !== null && (listing.distance === null || listing.distance > filters.maxCampusDistance)) {
            return false;
        }
        if (filters.availableNow && !listing.is_available_now) {
            return false;
        }
        if (filters.pets && !listing.pets_allowed) {
            return false;
        }
        if (filters.parking && !listing.has_parking) {
            return false;
        }
        if (filters.laundry && !listing.has_any_laundry) {
            return false;
        }
        if (filters.furnished && !listing.has_furnished) {
            return false;
        }
        if (filters.hideContactOnly && listing.availability_requires_contact) {
            return false;
        }
        return true;
    }

    function compareListings(left, right, sortBy) {
        switch (sortBy) {
            case "price_low":
                return compareNullable(left.total_monthly_cost ?? left.price, right.total_monthly_cost ?? right.price, 1);
            case "price_high":
                return compareNullable(left.total_monthly_cost ?? left.price, right.total_monthly_cost ?? right.price, -1);
            case "soonest":
                return compareNullable(daysUntilValue(left), daysUntilValue(right), 1);
            case "largest":
                return compareNullable(left.sqft, right.sqft, -1);
            case "closest_to_me":
                return compareNullable(left.userDistanceMiles, right.userDistanceMiles, 1);
            case "campus_distance":
            default:
                return compareNullable(left.distance, right.distance, 1);
        }
    }

    function renderResults(listings) {
        listingCount.textContent = String(state.allListings.length);
        resultsTitle.textContent = `${listings.length} listing${listings.length === 1 ? "" : "s"}`;

        if (!listings.length) {
            resultsRoot.innerHTML = "";
            emptyState.hidden = false;
            resultsSummary.textContent = "No results for those filters.";
            return;
        }

        emptyState.hidden = true;
        resultsSummary.textContent = state.userLocation
            ? "Sorted and mapped with your location when possible."
            : "Use your location to sort by proximity to you.";

        resultsRoot.innerHTML = listings.map(renderListingCard).join("");
    }

    function renderListingCard(listing) {
        const tags = [];
        if (listing.has_parking) {
            tags.push("Parking");
        }
        if (listing.has_any_laundry) {
            tags.push("Laundry");
        }
        if (listing.has_gym) {
            tags.push("Gym");
        }
        if (listing.has_furnished) {
            tags.push("Furnished");
        }
        if (listing.pets_allowed) {
            tags.push("Pets");
        }

        const userDistance = listing.userDistanceMiles === null
            ? ""
            : `<span>${formatMiles(listing.userDistanceMiles)} from you</span>`;

        return `
            <article class="browse-card">
                <div class="browse-card__header">
                    <div>
                        <p class="listing-rank">${escapeHtml(listing.housing_type || "Listing")}</p>
                        <h3>${escapeHtml(listing.property_name || "Unnamed listing")}</h3>
                        <p class="listing-address">${escapeHtml(listing.address || "Address unavailable")}</p>
                    </div>
                    ${listing.link ? `<a class="text-link" href="${escapeAttribute(listing.link)}" target="_blank" rel="noopener noreferrer">Contact / details</a>` : ""}
                </div>

                <div class="metric-grid browse-metric-grid">
                    <div class="metric">
                        <span class="metric-label">Monthly</span>
                        <strong>${escapeHtml(listing.total_monthly_cost_display || listing.price_display || "Unknown")}</strong>
                    </div>
                    <div class="metric">
                        <span class="metric-label">Move-in</span>
                        <strong>${escapeHtml(listing.move_in_cost_display || "Unknown")}</strong>
                    </div>
                    <div class="metric">
                        <span class="metric-label">Campus</span>
                        <strong>${escapeHtml(listing.distance_display || "Unknown")}</strong>
                    </div>
                    <div class="metric">
                        <span class="metric-label">Availability</span>
                        <strong>${escapeHtml(listing.availability_display || "Unknown")}</strong>
                    </div>
                </div>

                <div class="detail-row">
                    <span>${formatBedrooms(listing.bedrooms)} bd</span>
                    <span>${formatBedrooms(listing.bathrooms)} ba</span>
                    <span>${listing.sqft ? `${listing.sqft.toLocaleString()} sqft` : "sqft unknown"}</span>
                    <span>${listing.max_occupants ? `max ${listing.max_occupants}` : "occupancy unknown"}</span>
                    ${userDistance}
                </div>

                <div class="tag-row">
                    ${tags.map((tag) => `<span class="tag">${escapeHtml(tag)}</span>`).join("")}
                </div>

                <div class="browse-card__actions">
                    <button type="button" class="ghost-button" data-find-on-map="true" data-address="${escapeAttribute(listing.address || "")}">
                        Find on map
                    </button>
                </div>
            </article>
        `;
    }

    function renderMap(listings) {
        if (!state.mapEnabled || !map || !state.markerLayer || !state.userLayer) {
            return;
        }

        state.markerLayer.clearLayers();
        state.markersByAddress.clear();

        const grouped = groupListingsByAddress(listings);
        const bounds = [];

        grouped.forEach((group) => {
            if (group.lat === null || group.lng === null) {
                return;
            }

            const marker = L.circleMarker([group.lat, group.lng], {
                radius: 8,
                color: "#0a4b47",
                weight: 2,
                fillColor: "#0f766e",
                fillOpacity: 0.75,
            });

            marker.bindPopup(buildPopup(group));
            marker.addTo(state.markerLayer);
            state.markersByAddress.set(group.address, marker);
            bounds.push([group.lat, group.lng]);
        });

        if (state.userLocation) {
            state.userLayer.clearLayers();
            const userMarker = L.circleMarker([state.userLocation.lat, state.userLocation.lng], {
                radius: 9,
                color: "#7d1530",
                weight: 2,
                fillColor: "#b31c3d",
                fillOpacity: 0.9,
            }).bindPopup("You are here");
            userMarker.addTo(state.userLayer);
            bounds.push([state.userLocation.lat, state.userLocation.lng]);
        }

        const mappedCount = grouped.filter((group) => group.lat !== null && group.lng !== null).length;
        mapStatus.textContent = mappedCount
            ? `${mappedCount} address pin${mappedCount === 1 ? "" : "s"} currently on the map.`
            : "Pins load progressively the first time while addresses are geocoded.";

        if (bounds.length && !state.hasFitBounds) {
            map.fitBounds(bounds, { padding: [24, 24] });
            state.hasFitBounds = true;
        }
    }

    function groupListingsByAddress(listings) {
        const groups = new Map();

        listings.forEach((listing) => {
            if (!listing.address) {
                return;
            }
            const existing = groups.get(listing.address);
            if (existing) {
                existing.listings.push(listing);
                return;
            }
            groups.set(listing.address, {
                address: listing.address,
                lat: listing.latitude,
                lng: listing.longitude,
                listings: [listing],
            });
        });

        return Array.from(groups.values());
    }

    function buildPopup(group) {
        const preview = group.listings
            .slice(0, 3)
            .map((listing) => `<li>${escapeHtml(listing.property_name || "Listing")}</li>`)
            .join("");

        return `
            <div class="map-popup">
                <strong>${escapeHtml(group.address)}</strong>
                <p>${group.listings.length} listing${group.listings.length === 1 ? "" : "s"} here</p>
                <ul>${preview}</ul>
            </div>
        `;
    }

    function focusAddressOnMap(address) {
        if (!state.mapEnabled || !map) {
            mapStatus.textContent = "Map unavailable right now.";
            return;
        }

        if (!address) {
            return;
        }

        const marker = state.markersByAddress.get(address);
        if (!marker) {
            mapStatus.textContent = "That address is still loading onto the map.";
            return;
        }

        map.setView(marker.getLatLng(), 15, { animate: true });
        marker.openPopup();
    }

    function queueGeocoding(listings) {
        const addresses = Array.from(
            new Set(
                listings
                    .map((listing) => listing.address)
                    .filter((address) => address && !Object.prototype.hasOwnProperty.call(state.geocodeCache, address)),
            ),
        );

        addresses.forEach((address) => {
            if (state.geocodeQueued.has(address)) {
                return;
            }
            state.geocodeQueued.add(address);
            state.geocodeQueue.push(address);
        });

        if (!state.geocodeRunning && state.geocodeQueue.length) {
            runGeocodeQueue();
        }
    }

    async function runGeocodeQueue() {
        state.geocodeRunning = true;

        while (state.geocodeQueue.length) {
            const address = state.geocodeQueue.shift();
            if (!address) {
                continue;
            }

            try {
                const coords = await geocodeAddress(address);
                state.geocodeCache[address] = coords;
                saveGeocodeCache(state.geocodeCache);
                updateListingCoords(address, coords);
                applyFilters();
            } catch (error) {
                state.geocodeCache[address] = null;
                saveGeocodeCache(state.geocodeCache);
            } finally {
                await delay(350);
            }
        }

        state.geocodeQueued.clear();
        state.geocodeRunning = false;
    }

    async function geocodeAddress(address) {
        const params = new URLSearchParams({
            format: "jsonv2",
            limit: "1",
            q: address,
        });
        const response = await fetch(`https://nominatim.openstreetmap.org/search?${params.toString()}`);
        const payload = await response.json();

        if (!response.ok || !payload.length) {
            return null;
        }

        return {
            lat: Number(payload[0].lat),
            lng: Number(payload[0].lon),
        };
    }

    function updateListingCoords(address, coords) {
        state.allListings = state.allListings.map((listing) => {
            if (listing.address !== address || !coords) {
                return listing;
            }

            const updated = {
                ...listing,
                latitude: coords.lat,
                longitude: coords.lng,
            };

            if (state.userLocation) {
                updated.userDistanceMiles = haversineMiles(
                    state.userLocation.lat,
                    state.userLocation.lng,
                    coords.lat,
                    coords.lng,
                );
            }

            return updated;
        });
    }

    function useUserLocation() {
        if (!navigator.geolocation) {
            mapStatus.textContent = "Your browser does not support location access.";
            return;
        }

        navigator.geolocation.getCurrentPosition(
            (position) => {
                state.userLocation = {
                    lat: position.coords.latitude,
                    lng: position.coords.longitude,
                };

                state.allListings = state.allListings.map((listing) => {
                    if (listing.latitude === null || listing.longitude === null) {
                        return {
                            ...listing,
                            userDistanceMiles: null,
                        };
                    }
                    return {
                        ...listing,
                        userDistanceMiles: haversineMiles(
                            state.userLocation.lat,
                            state.userLocation.lng,
                            listing.latitude,
                            listing.longitude,
                        ),
                    };
                });

                state.hasFitBounds = false;
                applyFilters();
            },
            () => {
                mapStatus.textContent = "Location access was denied, so sorting by proximity to you is unavailable.";
            },
            { enableHighAccuracy: true, timeout: 8000 },
        );
    }

    function clearFilters() {
        filterNodes.search.value = "";
        filterNodes.maxMonthly.value = "";
        filterNodes.minBedrooms.value = "";
        filterNodes.maxCampusDistance.value = "";
        filterNodes.availableNow.checked = false;
        filterNodes.pets.checked = false;
        filterNodes.parking.checked = false;
        filterNodes.laundry.checked = false;
        filterNodes.furnished.checked = false;
        filterNodes.hideContactOnly.checked = false;
        filterNodes.sortBy.value = "campus_distance";
        applyFilters();
    }

    function loadGeocodeCache() {
        try {
            return JSON.parse(localStorage.getItem("housingGeocodeCache") || "{}");
        } catch {
            return {};
        }
    }

    function saveGeocodeCache(cache) {
        try {
            localStorage.setItem("housingGeocodeCache", JSON.stringify(cache));
        } catch {
            // Ignore storage failures.
        }
    }

    function haversineMiles(lat1, lon1, lat2, lon2) {
        const toRadians = (value) => value * (Math.PI / 180);
        const earthRadiusMiles = 3958.8;
        const dLat = toRadians(lat2 - lat1);
        const dLon = toRadians(lon2 - lon1);
        const a =
            Math.sin(dLat / 2) ** 2 +
            Math.cos(toRadians(lat1)) * Math.cos(toRadians(lat2)) * Math.sin(dLon / 2) ** 2;
        const c = 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
        return earthRadiusMiles * c;
    }

    function numberOrNull(value) {
        if (value === "" || value === null || value === undefined) {
            return null;
        }
        const parsed = Number(value);
        return Number.isFinite(parsed) ? parsed : null;
    }

    function compareNullable(left, right, direction) {
        const leftMissing = left === null || left === undefined || Number.isNaN(left);
        const rightMissing = right === null || right === undefined || Number.isNaN(right);

        if (leftMissing && rightMissing) {
            return 0;
        }
        if (leftMissing) {
            return 1;
        }
        if (rightMissing) {
            return -1;
        }
        if (left < right) {
            return -1 * direction;
        }
        if (left > right) {
            return 1 * direction;
        }
        return 0;
    }

    function daysUntilValue(listing) {
        if (listing.is_available_now) {
            return 0;
        }
        if (listing.availability_requires_contact || listing.availability_not_available) {
            return null;
        }
        return listing.days_until_available;
    }

    function formatBedrooms(value) {
        if (value === null || value === undefined) {
            return "?";
        }
        return Number.isInteger(value) ? String(value) : value.toFixed(1).replace(".0", "");
    }

    function formatMiles(value) {
        if (value === null || value === undefined) {
            return "";
        }
        return `${value.toFixed(1)} mi`;
    }

    function escapeHtml(value) {
        return String(value)
            .replaceAll("&", "&amp;")
            .replaceAll("<", "&lt;")
            .replaceAll(">", "&gt;")
            .replaceAll('"', "&quot;")
            .replaceAll("'", "&#39;");
    }

    function escapeAttribute(value) {
        return escapeHtml(value);
    }

    function delay(ms) {
        return new Promise((resolve) => setTimeout(resolve, ms));
    }
})();
