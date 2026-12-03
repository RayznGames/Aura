/*
==============================================================================
Aura 2.0
web/js/socket.js

WebSocket transport layer.

Responsibilities
----------------
• Own the browser WebSocket
• Automatic reconnection
• Send raw packets
• Receive raw packets
• Connection lifecycle notifications

This module intentionally knows nothing about Aura packets,
request IDs, conversations, chat, or UI.

It transports strings only.
==============================================================================
*/

(() => {

    "use strict";

    class SocketTransport {

        //==================================================================
        // Construction
        //==================================================================

        constructor() {

            this._socket = null;

            this._messageHandler = null;

            this._connectionHandler = null;

            this._manualDisconnect = false;

            this._reconnectDelay = 1000;

            this._maximumReconnectDelay = 10000;

            this._reconnectTimer = null;

            this._url = this._buildURL();

        }

        //==================================================================
        // Public API
        //==================================================================

        connect() {

            if (
                this._socket &&
                (
                    this._socket.readyState === WebSocket.OPEN ||
                    this._socket.readyState === WebSocket.CONNECTING
                )
            ) {
                return;
            }

            this._manualDisconnect = false;

            this._notifyConnection("connecting");

            this._socket = new WebSocket(this._url);

            this._installHandlers();

        }

        disconnect() {

            this._manualDisconnect = true;

            this._clearReconnectTimer();

            if (this._socket) {

                this._socket.close();

                this._socket = null;

            }

            this._notifyConnection("disconnected");

        }

        send(rawMessage) {

            if (!this.isConnected()) {
                return false;
            }

            this._socket.send(rawMessage);

            return true;

        }

        isConnected() {

            return (
                this._socket !== null &&
                this._socket.readyState === WebSocket.OPEN
            );

        }

        setMessageHandler(handler) {

            this._messageHandler = handler;

        }

        setConnectionHandler(handler) {

            this._connectionHandler = handler;

        }

        //==================================================================
        // Internal
        //==================================================================

        _buildURL() {

            const protocol =
                window.location.protocol === "https:"
                    ? "wss"
                    : "ws";

            return `${protocol}://${window.location.hostname}:8765`;

        }

        _installHandlers() {

            this._socket.addEventListener(
                "open",
                () => this._onOpen()
            );

            this._socket.addEventListener(
                "message",
                (event) => this._onMessage(event)
            );

            this._socket.addEventListener(
                "close",
                () => this._onClose()
            );

            this._socket.addEventListener(
                "error",
                () => this._onError()
            );

        }

        _onOpen() {

            this._reconnectDelay = 1000;

            this._notifyConnection("connected");

        }

        _onMessage(event) {

            if (typeof this._messageHandler === "function") {

                this._messageHandler(event.data);

            }

        }

        _onClose() {

            this._socket = null;

            if (this._manualDisconnect) {
                return;
            }

            this._notifyConnection("disconnected");

            this._scheduleReconnect();

        }

        _onError() {

            /*
            Browsers always follow an error with a close event.

            We intentionally perform no reconnect logic here to avoid
            duplicate reconnect attempts.
            */

        }

        //==================================================================
        // Reconnection
        //==================================================================

        _scheduleReconnect() {

            this._clearReconnectTimer();

            this._notifyConnection("reconnecting");

            this._reconnectTimer = window.setTimeout(() => {

                this.connect();

            }, this._reconnectDelay);

            this._reconnectDelay = Math.min(
                this._reconnectDelay * 2,
                this._maximumReconnectDelay
            );

        }

        _clearReconnectTimer() {

            if (this._reconnectTimer !== null) {

                clearTimeout(this._reconnectTimer);

                this._reconnectTimer = null;

            }

        }

        //==================================================================
        // Notifications
        //==================================================================

        _notifyConnection(state) {

            if (typeof this._connectionHandler === "function") {

                this._connectionHandler(state);

            }

        }

    }

    //==========================================================================
    // Global Singleton
    //==========================================================================

    window.Socket = new SocketTransport();

})();