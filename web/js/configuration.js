/*
==============================================================================
Aura 2.0
web/js/configuration.js

Model profile management UI.
==============================================================================
*/

(() => {

    "use strict";


    class Configuration {

        constructor() {

            this._overlay =
                document.getElementById(
                    "configuration-overlay"
                );

            this._window =
                document.getElementById(
                    "configuration-window"
                );

            this._profilesButton =
                document.getElementById(
                    "configuration-profiles-button"
                );

            this._createButton =
                document.getElementById(
                    "configuration-create");

            this._closeButton =
                document.getElementById(
                    "configuration-close"
                );

            this._profileList =
                document.getElementById(
                    "configuration-profiles"
                );

            this._profileName =
                document.getElementById(
                    "configuration-profile-name"
                );

            this._settings =
                document.getElementById(
                    "configuration-settings"
                );

            this._saveButton =
                document.getElementById(
                    "configuration-save"
                );

            this._status =
                document.getElementById(
                    "configuration-status"
                );

            this._activateButton =
                document.getElementById(
                    "configuration-activate"
                );


            this._activeProfile = null;

            this._currentProfile = null;

            this._currentConfiguration = null;

        }


        //==================================================================
        // Initialization
        //==================================================================

        initialize() {

            this._registerEvents();

        }


        //==================================================================
        // UI Events
        //==================================================================

        _registerEvents() {

            
            this._profilesButton?.addEventListener(
                "click",
                () => this.open()
            );          
            
            this._createButton?.addEventListener(
                "click",
                () => this._createProfile()
            );
            
            this._closeButton?.addEventListener(
                "click",
                () => this.close()
            );
            
            this._activateButton?.addEventListener(
                "click",
                () => this._activateProfile()
            );

            this._overlay?.addEventListener(
                "click",
                (event) => {
                    if (event.target ===this._overlay) 
                        {this.close();}
                }
            );


            this._saveButton?.addEventListener(
                "click",
                () => this._saveProfile()
            );


            document.addEventListener(
                "keydown",
                (event) => {
                    if (event.key === "Escape" &&!this._overlay.hidden) 
                        {this.close();}
                }
            );


            // --------------------------------------------------------------
            // Backend events
            // --------------------------------------------------------------

            Protocol.subscribe(
                "configuration.model.listed",
                (packet) =>
                    this._onProfileList(packet)
            );            

            Protocol.subscribe(
                "configuration.model.updated",
                (packet) =>
                    this._onProfileUpdated(packet)
            );
            
            Protocol.subscribe(
                "configuration.model.activated",
                (packet) =>
                    this._onProfileActivated(packet)
            );

            Protocol.subscribe(
                "configuration.model.created",
                (packet) =>
                    this._onProfileCreated(packet)
            );

            Protocol.subscribe(
                "configuration.model.saved",
                (packet) =>
                    this._onProfileSaved(packet)
            );

        }


        //==================================================================
        // Overlay
        //==================================================================

        open() {

            this._overlay.hidden = false;

            document.body.classList.add(
                "configuration-open"
            );


            this._setStatus(
                "Loading profiles..."
            );


            Protocol.sendEvent(
                "configuration.model.list"
            );

        }


        close() {

            this._overlay.hidden = true;

            document.body.classList.remove(
                "configuration-open"
            );

        }


        //==================================================================
        // Profile List
        //==================================================================

        _onProfileList(packet) {

            const payload =
                packet.payload;

            if (!payload) {
                return;
            }


            this._activeProfile =
                payload.active;


            this._renderProfileList(
                payload.profiles ?? []
            );


            // Load active profile automatically.

            Protocol.sendEvent(
                "configuration.model.get"
            );

        }


        _renderProfileList(profiles) {

            this._profileList.replaceChildren();


            for (
                const profile of profiles
            ) {

                const item =
                    document.createElement(
                        "button"
                    );


                item.type = "button";

                item.className =
                    "configuration-profile";


                if (
                    profile ===
                    this._activeProfile
                ) {

                    item.classList.add(
                        "active"
                    );

                }


                const name =
                    document.createElement(
                        "span"
                    );

                name.className =
                    "configuration-profile-name";

                name.textContent =
                    profile;


                item.appendChild(
                    name
                );


                if (
                    profile ===
                    this._activeProfile
                ) {

                    const badge =
                        document.createElement(
                            "span"
                        );

                    badge.className =
                        "configuration-profile-badge";

                    badge.textContent =
                        "Active";

                    item.appendChild(
                        badge
                    );

                }


                item.addEventListener(
                    "click",
                    () =>
                        this._loadProfile(
                            profile
                        )
                );


                this._profileList.appendChild(
                    item
                );

            }

        }


        //==================================================================
        // Profile Loading
        //==================================================================

        _loadProfile(profile) {

            this._setStatus(
                `Loading ${profile}...`
            );


            Protocol.sendEvent(
                "configuration.model.get",
                {
                    profile: profile
                }
            );

        }

        _onProfileActivated(packet) {
            const payload =
                packet.payload;

            this._activateButton.disabled =
                false;

            this._saveButton.disabled =
                false;

            if (!payload) {

                this._setStatus(
                    "Activation failed"
                );

                return;
            }

            this._activeProfile =
                payload.profile;

            this._setStatus(
                `Active: ${payload.profile}`
            );

            this._updateActiveProfileVisuals();

        }

        _onProfileUpdated(packet) {

            const payload =
                packet.payload;

            if (!payload) {
                return;
            }


            this._currentProfile =
                payload.profile;


            if (payload.active) {

                this._activeProfile =
                    payload.profile;

            }


            this._currentConfiguration =
                structuredClone(
                    payload.configuration
                );


            this._profileName.textContent =
                this._currentProfile;


            this._renderSettings();


            this._setStatus(
                payload.active
                    ? "Active profile"
                    : "Profile loaded"
            );


            this._updateActiveProfileVisuals();

        }
        
        _activateProfile() {

            if (!this._currentProfile) {
                return;
            }

            if (
                this._currentProfile ===
                this._activeProfile
            ) {

                this._setStatus(
                    "Profile is already active"
                );

                return;
            }

            this._activateButton.disabled = true;

            this._saveButton.disabled = true;

            this._setStatus(
                `Activating ${this._currentProfile}...`
            );

            Protocol.sendEvent(
                "configuration.model.activate",
                {
                    profile:
                        this._currentProfile
                }
            );

        }
        //==================================================================
        // Settings
        //==================================================================

        _renderSettings() {

            this._settings.replaceChildren();


            if (
                !this._currentConfiguration
            ) {

                return;

            }


            this._renderSection(
                "model",
                this._currentConfiguration.model
            );


            this._renderSection(
                "runtime",
                this._currentConfiguration.runtime
            );


            this._renderSection(
                "generation",
                this._currentConfiguration.generation
            );

        }


        _renderSection(
            sectionName,
            values
        ) {

            if (!values) {
                return;
            }


            const section =
                document.createElement(
                    "section"
                );


            section.className =
                "configuration-section";


            const heading =
                document.createElement(
                    "h3"
                );

            heading.textContent =
                sectionName;


            section.appendChild(
                heading
            );


            for (
                const [
                    key,
                    value
                ]
                of Object.entries(values)
            ) {

                section.appendChild(
                    this._createField(
                        sectionName,
                        key,
                        value
                    )
                );

            }


            this._settings.appendChild(
                section
            );

        }


        _createField(
            section,
            key,
            value
        ) {

            const field =
                document.createElement(
                    "label"
                );


            field.className =
                "configuration-field";


            const name =
                document.createElement(
                    "span"
                );


            name.textContent =
                key;


            let input;


            if (
                typeof value ===
                "boolean"
            ) {

                input =
                    document.createElement(
                        "input"
                    );

                input.type =
                    "checkbox";

                input.checked =
                    value;

            }

            else {

                input =
                    document.createElement(
                        "input"
                    );

                input.type =
                    "text";

                input.value =
                    value ?? "";

            }


            input.dataset.section =
                section;

            input.dataset.key =
                key;


            input.addEventListener(
                "input",
                () =>
                    this._updateValue(
                        input,
                        value
                    )
            );


            input.addEventListener(
                "change",
                () =>
                    this._updateValue(
                        input,
                        value
                    )
            );


            field.appendChild(
                name
            );

            field.appendChild(
                input
            );


            return field;

        }


        _updateValue(
            input,
            originalValue
        ) {

            const section =
                input.dataset.section;

            const key =
                input.dataset.key;


            if (
                !this._currentConfiguration ||
                !this._currentConfiguration[
                    section
                ]
            ) {

                return;

            }


            let value;


            if (
                typeof originalValue ===
                "boolean"
            ) {

                value =
                    input.checked;

            }

            else if (
                typeof originalValue ===
                "number"
            ) {

                value =
                    Number(
                        input.value
                    );

            }

            else {

                value =
                    input.value;

            }


            this._currentConfiguration[
                section
            ][key] = value;


            this._setStatus(
                "Unsaved changes"
            );

        }


        //==================================================================
        // Save
        //==================================================================

        _saveProfile() {

            if (
                !this._currentProfile ||
                !this._currentConfiguration
            ) {

                return;

            }


            this._setStatus(
                "Saving..."
            );


            this._saveButton.disabled =
                true;


            Protocol.sendEvent(
                "configuration.model.save",
                {
                    profile:
                        this._currentProfile,

                    configuration:
                        this._currentConfiguration
                }
            );

        }


        _onProfileSaved(packet) {

            const payload =
                packet.payload;


            this._saveButton.disabled =
                false;


            if (!payload) {

                this._setStatus(
                    "Save failed"
                );

                return;

            }


            this._currentProfile =
                payload.profile;


            this._currentConfiguration =
                structuredClone(
                    payload.configuration
                );


            this._renderSettings();


            this._setStatus(
                "Saved"
            );

        }

        _createProfile() {
            if (!this._currentConfiguration) {

                this._setStatus(
                    "No profile loaded"
                );

                return;
            }

            const profile =
                window.prompt(
                    "Enter a name for the new profile:"
                );

            if (
                profile === null ||
                !profile.trim()
            ) {

                return;
            }

            const name =
                profile.trim();

            this._setStatus(
                `Creating ${name}...`
            );

            this._createButton.disabled =
                true;

            Protocol.sendEvent(
                "configuration.model.create",
                {
                    profile: name,

                    configuration:
                        structuredClone(
                            this._currentConfiguration
                        )
                }
            );

        }

        _onProfileCreated(packet) {

            const payload =
                packet.payload;

            this._createButton.disabled =
                false;

            if (!payload) {

                this._setStatus(
                    "Profile creation failed"
                );

                return;
            }

            const profile =
                payload.profile;

            this._setStatus(
                `Created ${profile}`
            );

            // Refresh the profile listing.

            Protocol.sendEvent(
                "configuration.model.list"
            );

            // Load the newly-created profile
            // into the editor.

            Protocol.sendEvent(
                "configuration.model.get",
                {
                    profile: profile
                }
            );

        }
        //==================================================================
        // Visual State
        //==================================================================

        _updateActiveProfileVisuals() {

            const items =
                this._profileList.querySelectorAll(
                    ".configuration-profile"
                );


            items.forEach(
                (item) => {

                    const name =
                        item.querySelector(
                            ".configuration-profile-name"
                        )?.textContent;


                    item.classList.toggle(
                        "active",
                        name ===
                        this._activeProfile
                    );

                }
            );

        }


        _setStatus(message) {

            if (!this._status) {
                return;
            }


            this._status.textContent =
                message;

        }

    }


    //======================================================================
    // Global
    //======================================================================

    const configuration =
        new Configuration();


    window.Configuration =
        configuration;


    window.addEventListener(
        "DOMContentLoaded",
        () =>
            configuration.initialize()
    );

})();