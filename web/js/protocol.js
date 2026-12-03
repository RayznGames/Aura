/*
==============================================================================
Aura 2.0
web/js/protocol.js

Aura browser protocol.

Responsibilities
----------------
• Aura packet creation
• Request ID generation
• Packet serialization
• Packet deserialization
• Event dispatch
• Event subscriptions

This module sits above socket.js.

UI modules communicate only with the Protocol.

==============================================================================
*/

(() => {

    "use strict";

    const PROTOCOL_VERSION = 1;

    class AuraProtocol {

        //==================================================================
        // Construction
        //==================================================================

        constructor() {

            this._nextRequestId = 1;

            this._subscribers = new Map();

            Socket.setMessageHandler(
                (message) => this._receive(message)
            );

            Socket.setConnectionHandler(
                (state) => this._dispatchConnection(state)
            );

        }

        //==================================================================
        // Lifecycle
        //==================================================================

        connect() {

            Socket.connect();

        }

        disconnect() {

            Socket.disconnect();

        }

        isConnected() {

            return Socket.isConnected();

        }

        //==================================================================
        // Sending
        //==================================================================

        sendEvent(type, payload = {}) {

            const packet = {

                version: PROTOCOL_VERSION,

                type: type,

                request_id: this._requestId(),

                payload: payload

            };

            Socket.send(
                JSON.stringify(packet)
            );

        }

        //==================================================================
        // Subscriptions
        //==================================================================

        subscribe(eventName, callback) {

            if (!this._subscribers.has(eventName)) {

                this._subscribers.set(
                    eventName,
                    new Set()
                );

            }

            this._subscribers
                .get(eventName)
                .add(callback);

        }

        unsubscribe(eventName, callback) {

            const handlers =
                this._subscribers.get(eventName);

            if (!handlers) {
                return;
            }

            handlers.delete(callback);

        }

        //==================================================================
        // Incoming Packets
        //==================================================================

        _receive(rawPacket) {

            let packet;

            try {

                packet = JSON.parse(rawPacket);

            }

            catch {

                return;

            }

            if (
                packet.version !== PROTOCOL_VERSION ||
                typeof packet.type !== "string"
            ) {
                return;
            }

            this._dispatch(
                packet.type,
                packet
            );

        }

        //==================================================================
        // Dispatch
        //==================================================================

        _dispatch(eventName, packet) {

            const handlers =
                this._subscribers.get(eventName);

            if (!handlers) {
                return;
            }

            for (const handler of handlers) {

                handler(packet);

            }

        }

        _dispatchConnection(state) {

            const handlers =
                this._subscribers.get("connection");

            if (!handlers) {
                return;
            }

            for (const handler of handlers) {

                handler(state);

            }

        }

        //==================================================================
        // Helpers
        //==================================================================

        _requestId() {

            return String(
                this._nextRequestId++
            );

        }

    }

    //==========================================================================
    // Global Singleton
    //==========================================================================

    window.Protocol = new AuraProtocol();

})();