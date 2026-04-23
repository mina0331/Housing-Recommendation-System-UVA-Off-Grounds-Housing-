(function () {
    const rankingLists = Array.from(document.querySelectorAll("[data-ranking-list]"));
    if (!rankingLists.length) {
        return;
    }

    let draggedItem = null;

    rankingLists.forEach((list) => {
        updateRanking(list);
        list.addEventListener("click", handleListClick);
        list.addEventListener("dragstart", handleDragStart);
        list.addEventListener("dragover", handleDragOver);
        list.addEventListener("drop", handleDrop);
        list.addEventListener("dragend", handleDragEnd);
    });

    function handleListClick(event) {
        if (!(event.target instanceof Element)) {
            return;
        }

        const button = event.target.closest("[data-rank-move]");
        if (!(button instanceof HTMLElement)) {
            return;
        }

        const item = button.closest("[data-ranking-item]");
        const list = button.closest("[data-ranking-list]");
        const direction = button.getAttribute("data-rank-move");

        if (!(item instanceof HTMLElement) || !(list instanceof HTMLElement)) {
            return;
        }

        if (direction === "up" && item.previousElementSibling) {
            list.insertBefore(item, item.previousElementSibling);
        }

        if (direction === "down" && item.nextElementSibling) {
            list.insertBefore(item.nextElementSibling, item);
        }

        updateRanking(list);
    }

    function handleDragStart(event) {
        if (!(event.target instanceof Element)) {
            return;
        }

        const item = event.target.closest("[data-ranking-item]");
        if (!(item instanceof HTMLElement) || !event.dataTransfer) {
            return;
        }

        draggedItem = item;
        item.classList.add("is-dragging");
        event.dataTransfer.effectAllowed = "move";
        event.dataTransfer.setData("text/plain", item.querySelector("[data-rank-input]")?.getAttribute("name") || "");
    }

    function handleDragOver(event) {
        const list = event.currentTarget;
        if (!(list instanceof HTMLElement) || !(draggedItem instanceof HTMLElement)) {
            return;
        }

        event.preventDefault();
        const nextItem = getNextItem(list, event.clientY);
        if (!nextItem) {
            list.appendChild(draggedItem);
            return;
        }
        if (nextItem !== draggedItem) {
            list.insertBefore(draggedItem, nextItem);
        }
    }

    function handleDrop(event) {
        const list = event.currentTarget;
        if (!(list instanceof HTMLElement)) {
            return;
        }

        event.preventDefault();
        updateRanking(list);
    }

    function handleDragEnd(event) {
        if (!(event.target instanceof Element)) {
            draggedItem = null;
            return;
        }

        const list = event.currentTarget;
        const item = event.target.closest("[data-ranking-item]");

        if (item instanceof HTMLElement) {
            item.classList.remove("is-dragging");
        }
        draggedItem = null;

        if (list instanceof HTMLElement) {
            updateRanking(list);
        }
    }

    function getNextItem(list, cursorY) {
        const candidates = Array.from(
            list.querySelectorAll("[data-ranking-item]:not(.is-dragging)")
        );

        let closestOffset = Number.NEGATIVE_INFINITY;
        let closestItem = null;

        candidates.forEach((item) => {
            const rect = item.getBoundingClientRect();
            const offset = cursorY - rect.top - rect.height / 2;
            if (offset < 0 && offset > closestOffset) {
                closestOffset = offset;
                closestItem = item;
            }
        });

        return closestItem;
    }

    function updateRanking(list) {
        const items = Array.from(list.querySelectorAll("[data-ranking-item]"));

        items.forEach((item, index) => {
            const rank = index + 1;
            const number = item.querySelector("[data-rank-number]");
            const input = item.querySelector("[data-rank-input]");
            const upButton = item.querySelector('[data-rank-move="up"]');
            const downButton = item.querySelector('[data-rank-move="down"]');

            if (number instanceof HTMLElement) {
                number.textContent = String(rank);
            }
            if (input instanceof HTMLInputElement) {
                input.value = String(rank);
            }
            if (upButton instanceof HTMLButtonElement) {
                upButton.disabled = index === 0;
            }
            if (downButton instanceof HTMLButtonElement) {
                downButton.disabled = index === items.length - 1;
            }
        });
    }
})();
