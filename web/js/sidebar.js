/*
==============================================================================
Aura 2.0
web/js/sidebar.js

Conversation sidebar.

Responsibilities
----------------
• Render conversation list
• Conversation selection
• Create conversation
• Rename conversation
• Delete conversation

This module contains no networking logic.

All communication occurs through Protocol.js.
==============================================================================
*/

(() => {

    "use strict";

    class Sidebar {

        //==================================================================
        // Construction
        //==================================================================

        constructor() {

            this._list =
                document.getElementById("conversation-list");

            this._newButton =
                document.getElementById("new-conversation");

            this._activeConversation = null;

            this._registerEvents();

        }

        //==================================================================
        // Initialization
        //==================================================================

        initialize() {

            Protocol.subscribe(
                "conversation.updated",
                (packet) => this._render(packet.payload)
            );

            this._newButton.addEventListener(
                "click",
                () => this._createConversation()
            );

        }

        //==================================================================
        // Rendering
        //==================================================================

        _render(payload) {

            this._activeConversation = payload.active;

            this._list.replaceChildren();

            const conversations =
                payload.conversations ?? [];

            if (conversations.length === 0) {

                this._renderEmpty();

                return;

            }

            for (const conversation of conversations) {

                this._list.appendChild(
                    this._createConversationElement(conversation)
                );

            }

        }

        _renderEmpty() {

            const empty =
                document.createElement("div");

            empty.className = "sidebar-empty";

            empty.textContent =
                "No conversations.";

            this._list.appendChild(empty);

        }

        _createConversationElement(conversation) {

            const item =
                document.createElement("div");

            item.className = "conversation-item";

            if (conversation.id === this._activeConversation) {

                item.classList.add("active");

            }

            //--------------------------------------------------------------
            // Title
            //--------------------------------------------------------------

            const title =
                document.createElement("div");

            title.className =
                "conversation-title";

            title.textContent =
                conversation.title;

            //--------------------------------------------------------------
            // Actions
            //--------------------------------------------------------------

            const actions =
                document.createElement("div");

            actions.className =
                "conversation-actions";

            const renameButton =
                this._createActionButton(
                    "✎",
                    () => this._renameConversation(conversation)
                );

            const deleteButton =
                this._createActionButton(
                    "✕",
                    () => this._deleteConversation(conversation)
                );

            actions.appendChild(renameButton);

            actions.appendChild(deleteButton);

            //--------------------------------------------------------------
            // Open Conversation
            //--------------------------------------------------------------

            item.addEventListener(
                "click",
                () => this._openConversation(conversation.id)
            );

            item.appendChild(title);

            item.appendChild(actions);

            return item;

        }

        _createActionButton(symbol, handler) {

            const button =
                document.createElement("button");

            button.className =
                "conversation-action";

            button.type = "button";

            button.textContent = symbol;

            button.addEventListener("click", (event) => {

                event.stopPropagation();

                handler();

            });

            return button;

        }

        //==================================================================
        // Actions
        //==================================================================

        _createConversation() {

            Protocol.sendEvent(
                "conversation.create"
            );

        }

        _openConversation(id) {

            Protocol.sendEvent(
                "conversation.open",
                {
                    id: id
                }
            );

        }

        _renameConversation(conversation) {

            const title = prompt(
                "Rename conversation",
                conversation.title
            );

            if (
                title === null ||
                title.trim() === ""
            ) {
                return;
            }

            Protocol.sendEvent(
                "conversation.rename",
                {
                    id: conversation.id,
                    title: title.trim()
                }
            );

        }

        _deleteConversation(conversation) {

            const confirmed = confirm(
                `Delete "${conversation.title}"?`
            );

            if (!confirmed) {
                return;
            }

            Protocol.sendEvent(
                "conversation.delete",
                {
                    id: conversation.id
                }
            );

        }

        //==================================================================
        // Connection
        //==================================================================

        _registerEvents() {

            Protocol.subscribe(
                "connection",
                (state) => {

                    if (state === "connected") {

                        Protocol.sendEvent(
                            "conversation.list"
                        );

                    }

                }
            );

        }

    }

    //==========================================================================
    // Global Singleton
    //==========================================================================
    const sidebar = new Sidebar();
    window.Sidebar = sidebar;

    window.addEventListener(
        "DOMContentLoaded",
        () => sidebar.initialize()
    );

})();