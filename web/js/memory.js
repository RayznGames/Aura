/*
==============================================================================
Aura 2.0
web/js/memory.js

Memory frontend.

Responsibilities
----------------
• Maintain the browser's current memory snapshot.
• Render the memory panel.
• React to memory.updated events.
• Show a non-blocking "Memory updated" notification for actual revisions.
• Keep all memory behavior presentation-only.

The backend remains the authoritative owner of memory state.
==============================================================================
*/

(() => {

    "use strict";


    class MemoryUI {

        //==================================================================
        // Construction
        //==================================================================

        constructor() {

            this._overlay =
                document.getElementById("memory-overlay");

            this._window =
                document.getElementById("memory-window");

            this._button =
                document.getElementById("memory-button");

            this._closeButton =
                document.getElementById("memory-close");

            this._dismissButton =
                document.getElementById("memory-dismiss");

            this._body =
                document.getElementById("memory-body");

            this._subtitle =
                document.getElementById("memory-subtitle");

            this._status =
                document.getElementById("memory-status");

            this._toastRegion =
                document.getElementById("memory-toast-region");

            this._memory = null;
            this._activeConversationId = null;
            this._initializedConversations = new Set();
            this._toastTimer = null;

        }


        //==================================================================
        // Initialization
        //==================================================================

        initialize() {

            this._registerUIEvents();
            this._registerProtocolEvents();

            this._render();

        }


        //==================================================================
        // Public State
        //==================================================================

        get memory() {

            return this._memory;

        }


        //==================================================================
        // UI Events
        //==================================================================

        _registerUIEvents() {

            this._button?.addEventListener(
                "click",
                () => this.open()
            );

            this._closeButton?.addEventListener(
                "click",
                () => this.close()
            );

            this._dismissButton?.addEventListener(
                "click",
                () => this.close()
            );

            this._overlay?.addEventListener(
                "click",
                (event) => {

                    if (event.target === this._overlay) {
                        this.close();
                    }

                }
            );

            document.addEventListener(
                "keydown",
                (event) => {

                    if (
                        event.key === "Escape" &&
                        this._overlay &&
                        !this._overlay.hidden
                    ) {
                        this.close();
                    }

                }
            );

        }


        //==================================================================
        // Backend Events
        //==================================================================

        _registerProtocolEvents() {

            Protocol.subscribe(
                "memory.updated",
                (packet) => this._onMemoryUpdated(packet)
            );

            Protocol.subscribe(
                "conversation.updated",
                (packet) => this._onConversationUpdated(packet)
            );

            Protocol.subscribe(
                "connection",
                (state) => {

                    if (state !== "connected") {
                        return;
                    }

                    /*
                     * Memory is delivered by memory.updated when a
                     * conversation is opened. We deliberately do not
                     * issue a separate memory request because the
                     * backend already exposes memory through the
                     * existing event stream.
                     */

                    this._setStatus("");
                }
            );

        }


        _onConversationUpdated(packet) {

            const active =
                packet?.payload?.active ?? null;

            if (active !== this._activeConversationId) {

                this._activeConversationId = active;
                this._memory = null;

                this._setStatus("");
                this._render();

            }

        }


        _onMemoryUpdated(packet) {

            const nextMemory =
                packet?.payload?.memory ?? null;

            const nextConversationId =
                nextMemory?.metadata?.conversation_id ?? null;

            const previousMemory =
                this._memory;

            const previousConversationId =
                this._activeConversationId;

            this._activeConversationId =
                nextConversationId;

            this._memory =
                nextMemory;

            const previousRevision =
                Number(
                    previousMemory?.metadata?.revision ?? 0
                );

            const nextRevision =
                Number(
                    nextMemory?.metadata?.revision ?? 0
                );

            const conversationChanged =
                previousConversationId !== null &&
                nextConversationId !== previousConversationId;

            const firstSnapshotForConversation =
                !this._initializedConversations.has(
                    nextConversationId
                );

            if (nextConversationId !== null) {

                this._initializedConversations.add(
                    nextConversationId
                );

            }

            this._render();

            /*
             * Do not announce the initial memory snapshot when opening
             * a conversation. Only announce a genuine revision change.
             */
            if (
                previousMemory &&
                !conversationChanged &&
                !firstSnapshotForConversation &&
                nextRevision > previousRevision
            ) {

                this._showToast(
                    "Memory updated"
                );

            }

        }


        //==================================================================
        // Overlay
        //==================================================================

        open() {

            if (!this._overlay) {
                return;
            }

            this._render();

            this._overlay.hidden = false;

            document.body.classList.add(
                "memory-open"
            );

            this._setStatus(
                this._memory
                    ? `Revision ${this._revision()}`
                    : "No memory loaded"
            );

            requestAnimationFrame(
                () => this._closeButton?.focus()
            );

        }


        close() {

            if (!this._overlay) {
                return;
            }

            this._overlay.hidden = true;

            document.body.classList.remove(
                "memory-open"
            );

            this._button?.focus();

        }


        //==================================================================
        // Rendering
        //==================================================================

        _render() {

            if (!this._body) {
                return;
            }

            this._body.replaceChildren();

            if (!this._memory) {

                this._renderEmpty();

                return;

            }

            const sections = [
                ["Concepts", "concepts"],
                ["Facts", "facts"],
                ["Decisions", "decisions"],
                ["Open items", "open_items"],
                ["References", "references"]
            ];

            const fragment =
                document.createDocumentFragment();

            const hasPersistentContent =
                sections.some(
                    ([, key]) =>
                        Array.isArray(this._memory[key]) &&
                        this._memory[key].length > 0
                );

            if (!hasPersistentContent) {

                const empty =
                    document.createElement("div");

                empty.className =
                    "memory-empty memory-empty-inline";

                empty.textContent =
                    "Aura has not stored any persistent memory for this conversation yet.";

                fragment.appendChild(empty);

            } else {

                sections.forEach(
                    ([label, key]) => {

                        const values =
                            Array.isArray(this._memory[key])
                                ? this._memory[key]
                                : [];

                        if (values.length === 0) {
                            return;
                        }

                        fragment.appendChild(
                            this._createSection(
                                label,
                                values
                            )
                        );

                    }
                );

            }

            const episodes =
                Array.isArray(this._memory.episodes)
                    ? this._memory.episodes
                    : [];

            if (episodes.length > 0) {

                fragment.appendChild(
                    this._createEpisodesSection(
                        episodes
                    )
                );

            }

            fragment.appendChild(
                this._createMetadataSection()
            );

            this._body.appendChild(fragment);

        }


        _renderEmpty() {

            const empty =
                document.createElement("div");

            empty.className =
                "memory-empty";

            empty.innerHTML = `
                <div class="memory-empty-icon" aria-hidden="true">M</div>
                <h3>No memory loaded</h3>
                <p>
                    Open a conversation to inspect the memory
                    Aura has persisted for it.
                </p>
            `;

            this._body.appendChild(empty);

            if (this._subtitle) {
                this._subtitle.textContent =
                    "No memory loaded";
            }

        }


        _createSection(label, values) {

            const section =
                document.createElement("section");

            section.className =
                "memory-section";

            const heading =
                document.createElement("h3");

            heading.className =
                "memory-section-title";

            heading.textContent =
                label;

            const list =
                document.createElement("ul");

            list.className =
                "memory-list";

            values.forEach(
                (value) => {

                    const item =
                        document.createElement("li");

                    item.textContent =
                        String(value);

                    list.appendChild(item);

                }
            );

            section.appendChild(heading);
            section.appendChild(list);

            return section;

        }


        _createEpisodesSection(episodes) {

            const section =
                document.createElement("section");

            section.className =
                "memory-section memory-episodes";

            const heading =
                document.createElement("h3");

            heading.className =
                "memory-section-title";

            heading.textContent =
                `Episodes (${episodes.length})`;

            section.appendChild(heading);

            const list =
                document.createElement("div");

            list.className =
                "memory-episode-list";

            episodes
                .slice()
                .reverse()
                .forEach(
                    (episode) => {

                        const card =
                            document.createElement("article");

                        card.className =
                            "memory-episode";

                        const date =
                            document.createElement("time");

                        date.className =
                            "memory-episode-date";

                        date.textContent =
                            this._formatDate(
                                episode.created
                            );

                        const summary =
                            document.createElement("p");

                        summary.className =
                            "memory-episode-summary";

                        summary.textContent =
                            episode.summary ||
                            "No episode summary.";

                        card.appendChild(date);
                        card.appendChild(summary);

                        const episodeGroups = [
                            ["Concepts", episode.concepts],
                            ["Facts", episode.facts],
                            ["Decisions", episode.decisions],
                            ["Open items", episode.open_items],
                            ["References", episode.references]
                        ];

                        episodeGroups.forEach(
                            ([label, values]) => {

                                if (
                                    !Array.isArray(values) ||
                                    values.length === 0
                                ) {
                                    return;
                                }

                                const group =
                                    document.createElement("div");

                                group.className =
                                    "memory-episode-group";

                                const groupLabel =
                                    document.createElement("span");

                                groupLabel.className =
                                    "memory-episode-group-label";

                                groupLabel.textContent =
                                    label;

                                group.appendChild(
                                    groupLabel
                                );

                                values.forEach(
                                    (value) => {

                                        const tag =
                                            document.createElement("span");

                                        tag.className =
                                            "memory-episode-tag";

                                        tag.textContent =
                                            String(value);

                                        group.appendChild(tag);

                                    }
                                );

                                card.appendChild(group);

                            }
                        );

                        list.appendChild(card);

                    }
                );

            section.appendChild(list);

            return section;

        }


        _createMetadataSection() {

            const metadata =
                this._memory?.metadata || {};

            const section =
                document.createElement("section");

            section.className =
                "memory-section memory-metadata";

            const heading =
                document.createElement("h3");

            heading.className =
                "memory-section-title";

            heading.textContent =
                "Memory information";

            const grid =
                document.createElement("dl");

            grid.className =
                "memory-metadata-grid";

            const fields = [
                ["Revision", metadata.revision ?? 0],
                ["Episodes", metadata.episode_count ?? 0],
                ["Messages", metadata.message_count ?? 0],
                ["Updated", this._formatDate(metadata.updated)]
            ];

            fields.forEach(
                ([label, value]) => {

                    const term =
                        document.createElement("dt");

                    term.textContent =
                        label;

                    const description =
                        document.createElement("dd");

                    description.textContent =
                        String(value);

                    grid.appendChild(term);
                    grid.appendChild(description);

                }
            );

            section.appendChild(heading);
            section.appendChild(grid);

            if (this._subtitle) {

                this._subtitle.textContent =
                    metadata.conversation_id
                        ? `Conversation ${metadata.conversation_id}`
                        : "Memory";

            }

            return section;

        }


        //==================================================================
        // Notification
        //==================================================================

        _showToast(message) {

            if (!this._toastRegion) {
                return;
            }

            this._toastRegion.replaceChildren();

            const toast =
                document.createElement("div");

            toast.className =
                "memory-toast";

            toast.innerHTML = `
                <span class="memory-toast-mark" aria-hidden="true">✓</span>
                <span class="memory-toast-message"></span>
            `;

            toast.querySelector(
                ".memory-toast-message"
            ).textContent = message;

            this._toastRegion.appendChild(
                toast
            );

            clearTimeout(
                this._toastTimer
            );

            requestAnimationFrame(
                () => toast.classList.add("visible")
            );

            this._toastTimer =
                setTimeout(
                    () => {

                        toast.classList.remove(
                            "visible"
                        );

                        setTimeout(
                            () => {

                                if (
                                    toast.parentElement ===
                                    this._toastRegion
                                ) {
                                    toast.remove();
                                }

                            },
                            220
                        );

                    },
                    2200
                );

        }


        //==================================================================
        // Helpers
        //==================================================================

        _revision() {

            return this._memory?.metadata?.revision ?? 0;

        }


        _setStatus(message) {

            if (this._status) {
                this._status.textContent =
                    message;
            }

        }


        _formatDate(value) {

            if (!value) {
                return "Unknown";
            }

            const date =
                new Date(value);

            if (Number.isNaN(date.getTime())) {
                return String(value);
            }

            return date.toLocaleString(
                undefined,
                {
                    dateStyle: "medium",
                    timeStyle: "short"
                }
            );

        }

    }


    //==========================================================================
    // Global Singleton
    //==========================================================================

    const memory =
        new MemoryUI();

    window.Memory =
        memory;

    window.addEventListener(
        "DOMContentLoaded",
        () => memory.initialize()
    );

})();
