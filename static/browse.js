(function () {
    const configNode = document.getElementById("browse-config");
    if (!configNode) {
        return;
    }

    const config = JSON.parse(configNode.textContent);
    const listingCount = document.getElementById("listing-count");
    const resultsTitle = document.getElementById("results-title");
    const resultsSummary = document.getElementById("results-summary");
    const resultsRoot = document.getElementById("browse-results");
    const emptyState = document.getElementById("browse-empty");

    const state = {
        allListings: [],
        filteredListings: [],
    };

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
        clearFilters: document.getElementById("clear-filters"),
    };

    attachEvents();
    fetchListings();

    function attachEvents() {
        Object.entries(filterNodes).forEach(([key, node]) => {
            if (!node || key === "clearFilters") {
                return;
            }
            node.addEventListener("input", applyFilters);
            node.addEventListener("change", applyFilters);
        });

        filterNodes.clearFilters.addEventListener("click", clearFilters);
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
            resultsSummary.textContent = error.message || "Could not load listings.";
            resultsRoot.innerHTML = "";
            emptyState.hidden = false;
        }
    }

    function normalizeListing(listing) {
        return {
            ...listing,
            searchText: `${listing.property_name || ""} ${listing.address || ""} ${listing.housing_type || ""}`.toLowerCase(),
        };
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
        resultsSummary.textContent = `Showing ${listings.length} of ${state.allListings.length} listings from the current database snapshot.`;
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
                </div>

                <div class="tag-row">
                    ${tags.map((tag) => `<span class="tag">${escapeHtml(tag)}</span>`).join("")}
                </div>

                ${renderAmenitiesCard(listing)}
            </article>
        `;
    }

    function renderAmenitiesCard(listing) {
        if (!listing.property_id) {
            return "";
        }

        return `
            <section class="amenities-card" data-amenities-card data-property-id="${listing.property_id}">
                <div class="amenities-card__header">
                    <div>
                        <span class="metric-label">Amenities</span>
                        <p class="amenities-card__copy">Load normalized amenities, then open any item for specifics.</p>
                    </div>
                    <button
                        type="button"
                        class="ghost-button amenities-toggle"
                        data-amenities-toggle
                        data-property-id="${listing.property_id}"
                        aria-expanded="false"
                    >
                        Show amenities
                    </button>
                </div>
                <div class="amenities-panel" data-amenities-panel hidden></div>
            </section>
        `;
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
})();
