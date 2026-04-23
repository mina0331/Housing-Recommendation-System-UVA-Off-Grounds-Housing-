(function () {
    const amenitiesCache = new Map();

    document.addEventListener("click", (event) => {
        const toggle = event.target.closest("[data-amenities-toggle]");
        if (!(toggle instanceof HTMLElement)) {
            return;
        }

        const card = toggle.closest("[data-amenities-card]");
        const panel = card?.querySelector("[data-amenities-panel]");
        const propertyId = toggle.getAttribute("data-property-id");

        if (!(card instanceof HTMLElement) || !(panel instanceof HTMLElement) || !propertyId) {
            return;
        }

        void handleToggle(card, panel, toggle, propertyId);
    });

    async function handleToggle(card, panel, toggle, propertyId) {
        const isOpen = !panel.hidden;
        if (isOpen) {
            setExpanded(toggle, panel, false);
            return;
        }

        if (panel.dataset.loaded !== "true") {
            await loadAmenities(panel, toggle, propertyId);
        }

        setExpanded(toggle, panel, true);
    }

    function setExpanded(toggle, panel, expanded) {
        panel.hidden = !expanded;
        toggle.setAttribute("aria-expanded", String(expanded));
        toggle.textContent = expanded ? "Hide amenities" : "Show amenities";
    }

    async function loadAmenities(panel, toggle, propertyId) {
        toggle.disabled = true;
        panel.hidden = false;
        panel.innerHTML = '<p class="amenities-status">Loading amenities...</p>';

        try {
            let payload = amenitiesCache.get(propertyId);
            if (!payload) {
                const response = await fetch(`/api/property-amenities?property_id=${encodeURIComponent(propertyId)}`);
                payload = await response.json();
                if (!response.ok || payload.status !== "ok") {
                    throw new Error(payload.message || "Could not load amenities.");
                }
                amenitiesCache.set(propertyId, payload);
            }

            renderAmenities(panel, payload.amenities || []);
            panel.dataset.loaded = "true";
        } catch (error) {
            panel.innerHTML = `<p class="amenities-status amenities-status--error">${escapeHtml(error.message || "Could not load amenities.")}</p>`;
        } finally {
            toggle.disabled = false;
        }
    }

    function renderAmenities(panel, amenities) {
        if (!amenities.length) {
            panel.innerHTML = '<p class="amenities-status">No amenity details are available for this property yet.</p>';
            return;
        }

        panel.innerHTML = `
            <div class="amenities-group-list">
                ${amenities.map(renderAmenityGroup).join("")}
            </div>
        `;
    }

    function renderAmenityGroup(amenity) {
        const specifics = Array.isArray(amenity.specifics) ? amenity.specifics : [];
        const detailBody = specifics.length
            ? `<ul class="amenity-specifics">${specifics.map((item) => `<li>${escapeHtml(item)}</li>`).join("")}</ul>`
            : '<p class="amenity-empty">No detailed entries were captured for this amenity.</p>';

        return `
            <details class="amenity-group">
                <summary>
                    <span>${escapeHtml(amenity.name || "Amenity")}</span>
                    <span class="amenity-group__meta">${specifics.length ? `${specifics.length} detail${specifics.length === 1 ? "" : "s"}` : "No details"}</span>
                </summary>
                ${detailBody}
            </details>
        `;
    }

    function escapeHtml(value) {
        return String(value)
            .replaceAll("&", "&amp;")
            .replaceAll("<", "&lt;")
            .replaceAll(">", "&gt;")
            .replaceAll('"', "&quot;")
            .replaceAll("'", "&#39;");
    }
})();
