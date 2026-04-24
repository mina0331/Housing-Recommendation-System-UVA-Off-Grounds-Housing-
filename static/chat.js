(function () {
    const form = document.getElementById("chat-form");
    const input = document.getElementById("chat-input");
    const history = document.getElementById("chat-history");
    const resetButton = document.getElementById("chat-reset");

    if (!form || !input || !history || !resetButton) {
        return;
    }

    form.addEventListener("submit", async (event) => {
        event.preventDefault();
        const message = input.value.trim();
        if (!message) {
            return;
        }

        appendMessage({ role: "user", content: message });
        input.value = "";
        setBusy(true);

        try {
            const response = await fetch("/api/chat", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ message }),
            });
            const payload = await response.json();
            if (!response.ok || payload.status !== "ok") {
                throw new Error(payload.message || "Could not send chat message.");
            }
            replaceHistory(payload.history || []);
        } catch (error) {
            appendMessage({ role: "assistant", content: error.message || "Something went wrong." });
        } finally {
            setBusy(false);
        }
    });

    resetButton.addEventListener("click", async () => {
        setBusy(true);
        try {
            const response = await fetch("/api/chat/reset", { method: "POST" });
            const payload = await response.json();
            if (!response.ok || payload.status !== "ok") {
                throw new Error(payload.message || "Could not reset chat.");
            }
            replaceHistory(payload.history || []);
        } catch (error) {
            appendMessage({ role: "assistant", content: error.message || "Could not reset chat." });
        } finally {
            setBusy(false);
        }
    });

    function setBusy(isBusy) {
        input.disabled = isBusy;
        resetButton.disabled = isBusy;
        const submit = form.querySelector('button[type="submit"]');
        if (submit) {
            submit.disabled = isBusy;
        }
    }

    function replaceHistory(messages) {
        history.innerHTML = "";
        messages.forEach(appendMessage);
        history.scrollTop = history.scrollHeight;
    }

    function appendMessage(message) {
        const article = document.createElement("article");
        article.className = `chat-message chat-message--${message.role || "assistant"}`;

        const paragraph = document.createElement("p");
        paragraph.textContent = message.content || "";
        article.appendChild(paragraph);

        if (message.results_url) {
            const link = document.createElement("a");
            link.href = message.results_url;
            link.className = "primary-button";
            link.textContent = "View matched listings";
            article.appendChild(link);
        }

        history.appendChild(article);
        history.scrollTop = history.scrollHeight;
    }
})();
