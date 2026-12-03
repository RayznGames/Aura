"""
Aura 2.0
backend/core/configuration_manager.py

Application and model configuration manager.

Responsibilities
----------------
• Load Aura application configuration
• Persist Aura application configuration
• Discover model profiles
• Load model profiles
• Track the active model profile
• Activate model profiles
• Create and delete model profiles
• Provide hierarchical configuration access

Application configuration
--------------------------
config/config.json

Contains configuration belonging to Aura itself:

    network
    http
    conversation

Model profiles
--------------
config/models/*.json

Contain configuration belonging to an individual model:
    model:{}
    runtime: {}
    generation: {}

Active profile
--------------
config/models/active.json

Contains only:
    {
        "profile": "..."
    }

This module intentionally contains no model-loading logic.

It does not know about llama.cpp.
It does not load or unload models.
"""

from __future__ import annotations

import json

from copy import deepcopy
from pathlib import Path
from typing import Any

from .exceptions import (
    ConfigurationError,
    ConfigurationMissingError,
    ConfigurationValidationError,
)


class ConfigurationManager:

    # ==================================================================
    # Paths
    # ==================================================================

    APPLICATION_FILE = "config.json"

    ACTIVE_FILE = "active.json"

    MODELS_DIRECTORY = "models"

    PROFILE_EXTENSION = ".json"

    # ==================================================================
    # Default Application Configuration
    # ==================================================================

    DEFAULT_APPLICATION_CONFIGURATION: dict[ str, Any] = {

        "network": {
            "host": "127.0.0.1",
            "port": 8765,
        },

        "http": {
            "host": "127.0.0.1",
            "port": 8000,
        },

        "conversation": {
            "directory": "conversation_files",
            "autosave": True,
        },
    }

    # ==================================================================
    # Construction
    # ==================================================================

    def __init__(
        self,
        directory: str | Path = "config",
    ) -> None:

        self._directory = Path(directory)
        self._application_path = (self._directory/ self.APPLICATION_FILE)
        self._models_directory = (self._directory/ self.MODELS_DIRECTORY)
        self._active_path = (self._models_directory/ self.ACTIVE_FILE)
        
        self._application: dict[str, Any] = {}
        self._active_profile: str | None = None
        self._model_configuration: dict[str, Any] = {}

        # --------------------------------------------------------------
        # Ensure directory structure exists.
        # --------------------------------------------------------------

        self._directory.mkdir(
            parents=True,
            exist_ok=True,
        )

        self._models_directory.mkdir(
            parents=True,
            exist_ok=True,
        )

        # --------------------------------------------------------------
        # Load application configuration.
        # --------------------------------------------------------------

        self._load_application()

        # --------------------------------------------------------------
        # Discover and restore active model profile.
        # --------------------------------------------------------------

        self._initialize_active_profile()

    # ==================================================================
    # Application Configuration
    # ==================================================================

    def _load_application(self) -> None:
        """
        Load config/config.json.

        If it does not exist, create it from defaults.
        """

        if not self._application_path.exists():

            self._application = deepcopy(
                self.DEFAULT_APPLICATION_CONFIGURATION
            )

            self._save_application()

            return

        try:

            with self._application_path.open(
                "r",
                encoding="utf-8",
            ) as file:

                loaded = json.load(file)

        except json.JSONDecodeError as exc:

            raise ConfigurationValidationError(
                "config.json contains invalid JSON."
            ) from exc

        if not isinstance(
            loaded,
            dict,
        ):

            raise ConfigurationValidationError(
                "config.json must contain a JSON object."
            )

        self._application = deepcopy(
            self.DEFAULT_APPLICATION_CONFIGURATION
        )

        self._merge(
            self._application,
            loaded,
        )

        self._validate_application(self._application)

    # ------------------------------------------------------------------

    def _save_application(self) -> None:
        """
        Persist config/config.json.
        """

        self._directory.mkdir(
            parents=True,
            exist_ok=True,
        )

        temporary = (
            self._application_path.with_suffix(
                ".json.tmp"
            )
        )

        try:

            with temporary.open(
                "w",
                encoding="utf-8",
            ) as file:

                json.dump(
                    self._application,
                    file,
                    indent=4,
                    ensure_ascii=False,
                )

                file.write("\n")

            temporary.replace(
                self._application_path
            )

        except OSError as exc:

            raise ConfigurationError(
                "Failed to save application configuration."
            ) from exc

    # ------------------------------------------------------------------

    def get(
        self,
        section: str,
        key: str,
        default: Any = None,
    ) -> Any:
        """
        Retrieve a value from application configuration.

        Existing Aura code can continue using this method for:

            network
            http
            conversation
        """

        return (
            self._application
            .get(section, {})
            .get(key, default)
        )

    # ------------------------------------------------------------------

    def set(
        self,
        section: str,
        key: str,
        value: Any,
        *,
        save: bool = True,
    ) -> None:
        """
        Update application configuration.
        """

        self._application.setdefault(
            section,
            {},
        )[key] = value

        if save:
            self._save_application()

    # ------------------------------------------------------------------

    def section(
        self,
        section: str,
    ) -> dict[str, Any]:
        """
        Return a copy of an application configuration section.
        """

        return deepcopy(
            self._application.get(
                section,
                {},
            )
        )

    # ==================================================================
    # Model Profile Discovery
    # ==================================================================

    def list_profiles(self) -> list[str]:
        """
        Return all available model profiles.

        Only JSON files directly inside config/models/ are considered.
        """

        profiles: list[str] = []

        for path in self._models_directory.glob(f"*{self.PROFILE_EXTENSION}"):

            if not path.is_file():
                continue

            if path.name == self.ACTIVE_FILE:
                continue

            profiles.append(path.stem)

        profiles.sort(key=str.casefold)
        return profiles

    # ------------------------------------------------------------------

    def profile_exists(
        self,
        profile: str,
    ) -> bool:
        """
        Return True if a model profile exists.
        """

        profile = self._normalize_profile_name(
            profile
        )

        return self._profile_path(
            profile
        ).is_file()

    # ==================================================================
    # Model Profile Loading
    # ==================================================================

    def load_profile(
        self,
        profile: str,
    ) -> dict[str, Any]:
        """
        Load a model profile without activating it.

        This is useful for validation before model switching.
        """

        profile = self._normalize_profile_name(
            profile
        )

        path = self._profile_path(
            profile
        )

        if not path.exists():

            raise ConfigurationMissingError(
                f"Model profile '{profile}' does not exist."
            )

        if not path.is_file():

            raise ConfigurationError(
                f"Model profile path is not a file:\n{path}"
            )

        try:

            with path.open(
                "r",
                encoding="utf-8",
            ) as file:

                loaded = json.load(file)

        except json.JSONDecodeError as exc:

            raise ConfigurationValidationError(
                f"Model profile '{profile}' "
                "contains invalid JSON."
            ) from exc

        if not isinstance(
            loaded,
            dict,
        ):

            raise ConfigurationValidationError(
                f"Model profile '{profile}' "
                "must contain a JSON object."
            )

        self._validate_model_profile(
            loaded,
            profile,
        )

        return deepcopy(
            loaded
        )

    # ==================================================================
    # Active Profile
    # ==================================================================

    def _initialize_active_profile(self) -> None:
        """
        Discover model profiles and restore the active profile.
        """

        profiles = self.list_profiles()

        if not profiles:

            self._active_profile = None
            self._model_configuration = {}

            return

        active = self._read_active_profile()

        # No active profile has been selected yet.
        if active is None:
            active = profiles[0]
            self._write_active_profile(active)

        # active.json points to something that is not
        # an actual discovered profile.
        if active not in profiles:

            raise ConfigurationMissingError(
                f"Active model profile '{active}' "
                f"does not exist in {self._models_directory}."
            )

        self._load_active_profile(active)
    # ------------------------------------------------------------------

    def _load_active_profile(
        self,
        profile: str,
    ) -> None:

        configuration = self.load_profile(
            profile
        )

        self._model_configuration = configuration

        self._active_profile = profile

    # ==================================================================
    # Profile Switching
    # ==================================================================

    def activate(
        self,
        profile: str,
    ) -> None:
        """
        Activate an existing model profile.

        Important:
        This changes configuration state only.

        It does NOT load or unload llama.cpp.

        LLMManager / ModelRuntime own model lifecycle.
        """

        profile = self._normalize_profile_name(
            profile
        )

        # --------------------------------------------------------------
        # Load and validate first.
        #
        # The current active profile remains untouched if this fails.
        # --------------------------------------------------------------

        configuration = self.load_profile(
            profile
        )

        # --------------------------------------------------------------
        # Commit configuration.
        # --------------------------------------------------------------

        self._model_configuration = configuration

        self._active_profile = profile

        self._write_active_profile(
            profile
        )

    # ==================================================================
    # Model Configuration Access
    # ==================================================================

    def get_model(
        self,
        section: str,
        key: str,
        default: Any = None,
    ) -> Any:
        """
        Retrieve a value from the active model profile.

        Example:

            configuration.get_model(
                "runtime",
                "gpu_layers",
            )
        """

        return (
            self._model_configuration
            .get(section, {})
            .get(key, default)
        )

    # ------------------------------------------------------------------

    def model_section(
        self,
        section: str,
    ) -> dict[str, Any]:
        """
        Return a copy of an active model profile section's settings.
        `model` : `runtime` : `generation`
        """

        return deepcopy(
            self._model_configuration.get(
                section,
                {},
            )
        )

    # ------------------------------------------------------------------

    @property
    def model_configuration(
        self,
    ) -> dict[str, Any]:
        """
        Return the complete active model profile.
        """
        return deepcopy(
            self._model_configuration
        )

    # ==================================================================
    # Profile Creation
    # ==================================================================

    def create_profile(
        self,
        profile: str,
        configuration: dict[str, Any],
        *,
        overwrite: bool = False,
    ) -> None:
        """
        Create a model profile.
        """

        profile = self._normalize_profile_name(
            profile
        )

        path = self._profile_path(
            profile
        )

        if path.exists() and not overwrite:

            raise ConfigurationError(
                f"Model profile '{profile}' "
                "already exists."
            )

        self._validate_model_profile(
            configuration,
            profile,
        )

        self._save_profile(
            profile,
            configuration,
        )

    # ==================================================================
    # Profile Saving
    # ==================================================================

    def save_profile(
        self,
        profile: str | None = None,
        configuration: dict[str, Any] | None = None,
    ) -> None:
        """
        Save a model profile.

        If profile is omitted, the active profile is saved.

        If configuration is omitted, the current active model
        configuration is saved.
        """

        if profile is None:

            if self._active_profile is None:

                raise ConfigurationError(
                    "No active model profile."
                )

            profile = self._active_profile

        profile = self._normalize_profile_name(
            profile
        )

        if configuration is None:

            configuration = deepcopy(
                self._model_configuration
            )

        self._validate_model_profile(
            configuration,
            profile,
        )

        self._save_profile(
            profile,
            configuration,
        )

        if profile == self._active_profile:

            self._model_configuration = deepcopy(
                configuration
            )

    # ==================================================================
    # Profile Deletion
    # ==================================================================

    def delete_profile(
        self,
        profile: str,
    ) -> None:
        """
        Delete a model profile.

        The active profile cannot be deleted.
        """

        profile = self._normalize_profile_name(
            profile
        )

        if not self.profile_exists(
            profile
        ):

            raise ConfigurationMissingError(
                f"Model profile '{profile}' "
                "does not exist."
            )

        if profile == self._active_profile:

            raise ConfigurationError(
                f"Cannot delete active model profile "
                f"'{profile}'."
            )

        self._profile_path(
            profile
        ).unlink()

    # ==================================================================
    # Active Profile Information
    # ==================================================================

    @property
    def active_profile(
        self,
    ) -> str | None:
        """
        Name of the currently active model profile.
        """

        return self._active_profile

    # ------------------------------------------------------------------

    @property
    def active_path(
        self,
    ) -> Path | None:
        """
        Path to the currently active model profile.
        """

        if self._active_profile is None:
            return None

        return self._profile_path(
            self._active_profile
        )

    # ------------------------------------------------------------------

    @property
    def application_path(
        self,
    ) -> Path:
        """
        Path to config.json.
        """

        return self._application_path

    # ------------------------------------------------------------------

    @property
    def models_directory(
        self,
    ) -> Path:
        """
        Model profile directory.
        """

        return self._models_directory

    # ------------------------------------------------------------------

    @property
    def directory(
        self,
    ) -> Path:
        """
        Root configuration directory.
        """

        return self._directory

    # ==================================================================
    # Internal: Profile Paths
    # ==================================================================

    def _profile_path(
        self,
        profile: str,
    ) -> Path:

        return (
            self._models_directory
            / f"{profile}{self.PROFILE_EXTENSION}"
        )

    # ------------------------------------------------------------------

    @staticmethod
    def _normalize_profile_name(profile: str) -> str:
        """
        Validate a profile name.
        Profile names may not contain path separators.
        """
        if not isinstance(profile,str):
            raise ConfigurationValidationError("Model profile name must be a string.")

        profile = profile.strip()

        if not profile:
            raise ConfigurationValidationError("Model profile name cannot be empty.")
        
        if profile == Path(ConfigurationManager.ACTIVE_FILE).stem:
            raise ConfigurationValidationError(
            "'active' is reserved and cannot "
            "be used as a profile name."
            )

        if profile.endswith(ConfigurationManager.PROFILE_EXTENSION):
            profile = profile[:-len(ConfigurationManager.PROFILE_EXTENSION)]


        path = Path(profile)

        if (path.name != profile or profile in {".", ".."} or "/" in profile or "\\" in profile):
            raise ConfigurationValidationError(
                f"Invalid model profile name: "
                f"'{profile}'.")
        return profile

    # ==================================================================
    # Internal: Persistence
    # ==================================================================

    def _save_profile(
        self,
        profile: str,
        configuration: dict[str, Any],
    ) -> None:

        path = self._profile_path(
            profile
        )

        self._models_directory.mkdir(
            parents=True,
            exist_ok=True,
        )

        temporary = path.with_suffix(
            ".json.tmp"
        )

        try:

            with temporary.open(
                "w",
                encoding="utf-8",
            ) as file:

                json.dump(
                    configuration,
                    file,
                    indent=4,
                    ensure_ascii=False,
                )

                file.write("\n")

            temporary.replace(
                path
            )

        except OSError as exc:

            raise ConfigurationError(
                f"Failed to save model profile "
                f"'{profile}'."
            ) from exc

    # ------------------------------------------------------------------

    def _read_active_profile(
        self,
    ) -> str | None:

        if not self._active_path.exists():
            return None
        try:
            with self._active_path.open("r",encoding="utf-8",) as file:
                data = json.load(file)

        except json.JSONDecodeError as exc:
            raise ConfigurationValidationError("active.json contains invalid JSON.") from exc

        if not isinstance(data,dict):

            raise ConfigurationValidationError(
                "active.json must contain a JSON object."
            )

        profile = data.get("profile")

        if profile is None:
            return None

        return profile

    # ------------------------------------------------------------------

    def _write_active_profile(
        self,
        profile: str,
    ) -> None:

        temporary = self._active_path.with_suffix(
            ".json.tmp"
        )

        try:

            with temporary.open(
                "w",
                encoding="utf-8",
            ) as file:

                json.dump(
                    {
                        "profile": profile,
                    },
                    file,
                    indent=4,
                )

                file.write("\n")

            temporary.replace(
                self._active_path
            )

        except OSError as exc:

            raise ConfigurationError(
                "Failed to save active model profile."
            ) from exc

    # ==================================================================
    # Validation
    # ==================================================================

    @staticmethod
    def _validate_application(
        configuration: dict[str, Any],
    ) -> None:

        for section in (
            "network",
            "http",
            "conversation",
        ):

            if not isinstance(
                configuration.get(
                    section,
                    {},
                ),
                dict,
            ):

                raise ConfigurationValidationError(
                    f"Application configuration "
                    f"section '{section}' must "
                    "be an object."
                )

    # ------------------------------------------------------------------

    @staticmethod
    def _validate_model_profile(
        configuration: dict[str, Any],
        profile: str,
    ) -> None:
        """
        Validate the structure of a model profile.

        This intentionally validates structure and types only.

        ModelRuntime will perform actual model-path and llama.cpp
        validation.
        """

        if not isinstance(
            configuration,
            dict,
        ):

            raise ConfigurationValidationError(
                f"Model profile '{profile}' "
                "must contain a JSON object."
            )

        for section in (
            "model",
            "runtime",
            "generation",
        ):

            if not isinstance(
                configuration.get(
                    section,
                ),
                dict,
            ):

                raise ConfigurationValidationError(
                    f"Model profile '{profile}' "
                    f"requires a '{section}' object."
                )

        model = configuration["model"]

        family = model.get(
            "family"
        )

        path = model.get(
            "path"
        )

        if not isinstance(
            family,
            str,
        ) or not family.strip():

            raise ConfigurationValidationError(
                f"Model profile '{profile}' "
                "requires model.family."
            )

        if not isinstance(
            path,
            str,
        ) or not path.strip():

            raise ConfigurationValidationError(
                f"Model profile '{profile}' "
                "requires model.path."
            )

        runtime = configuration["runtime"]

        context_length = runtime.get(
            "context_length"
        )

        gpu_layers = runtime.get(
            "gpu_layers"
        )

        if (
            not isinstance(
                context_length,
                int,
            )
            or context_length <= 0
        ):

            raise ConfigurationValidationError(
                f"Model profile '{profile}' "
                "requires a positive "
                "runtime.context_length."
            )

        if not isinstance(
            gpu_layers,
            int,
        ):

            raise ConfigurationValidationError(
                f"Model profile '{profile}' "
                "requires runtime.gpu_layers "
                "to be an integer."
            )

    # ==================================================================
    # Internal: Recursive Merge
    # ==================================================================

    @staticmethod
    def _merge(
        destination: dict[str, Any],
        source: dict[str, Any],
    ) -> None:

        for key, value in source.items():

            if (
                key in destination
                and isinstance(
                    destination[key],
                    dict,
                )
                and isinstance(
                    value,
                    dict,
                )
            ):

                ConfigurationManager._merge(
                    destination[key],
                    value,
                )

            else:

                destination[key] = deepcopy(
                    value
                )