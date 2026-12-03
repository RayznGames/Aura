/*
==============================================================================
Aura 2.0
web/js/ui.js

Application UI controller.

Responsibilities
----------------
• Connection status display
• Browser startup
• Theme initialization
• Global UI events

This module intentionally contains no business logic.

It coordinates the visual state of the application by subscribing to
Protocol events.
==============================================================================
*/

(() => {

    "use strict";

    class UI {

        //==================================================================
        // Construction
        //==================================================================

        constructor() {

            this._connectionStatus =
                document.getElementById("connection-status");

        }

        //==================================================================
        // Initialization
        //==================================================================

        initialize() {

            this._initializeTheme();

            Protocol.subscribe(
                "connection",
                (state) => this._updateConnection(state)
            );

            Protocol.connect();

        }

        //==================================================================
        // Theme
        //==================================================================

        _initializeTheme() {

            document.documentElement.dataset.theme = "dark";

        }

        //==================================================================
        // Connection Status
        //==================================================================

        _updateConnection(state) {

            this._connectionStatus.classList.remove(
                "status-connected",
                "status-connecting",
                "status-reconnecting",
                "status-disconnected"
            );

            switch (state) {

                case "connected":

                    this._connectionStatus.classList.add(
                        "status-connected"
                    );

                    this._connectionStatus.textContent =
                        "● Connected";

                    break;

                case "connecting":

                    this._connectionStatus.classList.add(
                        "status-connecting"
                    );

                    this._connectionStatus.textContent =
                        "● Connecting...";

                    break;

                case "reconnecting":

                    this._connectionStatus.classList.add(
                        "status-reconnecting"
                    );

                    this._connectionStatus.textContent =
                        "● Reconnecting...";

                    break;

                default:

                    this._connectionStatus.classList.add(
                        "status-disconnected"
                    );

                    this._connectionStatus.textContent =
                        "● Disconnected";

                    break;

            }

        }

    }

    //==========================================================================
    // Global Singleton
    //==========================================================================
    const ui = new UI();
    window.UI = ui;

    window.addEventListener(
        "DOMContentLoaded",
        () => ui.initialize()
    );

})();