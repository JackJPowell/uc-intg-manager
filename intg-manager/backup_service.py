"""
Integration Backup Service.

This module provides functionality to backup and restore integration
configurations using the UC Remote's setup API flow.

Two setup flows are supported. A driver whose setup_data_schema has the field
``uc.expert`` uses the flow of the Unfolded Circle Rust SDK; all other drivers
use the choice flow.

The choice flow:
1. POST /intg/setup with driver_id, reconfigure=true, setup_data={} (initiates setup mode)
2. GET /intg/setup/{driver_id} to retrieve the setup page with choices
3. Parse the response to get the first dropdown choice ID
4. PUT /intg/setup/{driver_id} with input_values={choice, action=backup}
5. GET /intg/setup/{driver_id} to retrieve the updated page with backup data
6. Parse the response to extract backup_data from textarea field

The Rust SDK flow (backup is part of the advanced setup only):
1. POST /intg/setup with driver_id, reconfigure=true, setup_data={uc.expert: "true"}
2. GET /intg/setup/{driver_id} until the menu with the dropdown uc.action is shown
3. PUT /intg/setup/{driver_id} with input_values={uc.action: backup}
4. GET /intg/setup/{driver_id} until the textarea uc.config holds the backup
5. DELETE /intg/setup/{driver_id}; the backup page changes nothing

:license: Mozilla Public License Version 2.0, see LICENSE for more details.
"""

import asyncio
import json
import logging
import os
import time
from datetime import datetime
from typing import Any

from unfurled.api import CoreAPI
from unfurled.helpers.exceptions import UnfurledError

from const import API_DELAY, MANAGER_DATA_FILE, Settings

_LOG = logging.getLogger(__name__)

# Backup storage file
BACKUP_FILE = MANAGER_DATA_FILE

# Field ids and the backup action of the setup pages of the Unfolded Circle Rust SDK.
SDK_EXPERT_FIELD = "uc.expert"
SDK_ACTION_FIELD = "uc.action"
SDK_CONFIG_FIELD = "uc.config"
SDK_BACKUP_ACTION = "backup"

# Seconds the Rust SDK flow waits for each setup page.
SETUP_PAGE_TIMEOUT = 15


def _load_backups() -> dict[str, Any]:
    """Load the backup data from disk."""
    if os.path.exists(BACKUP_FILE):
        try:
            with open(BACKUP_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                # Migrate old format to new format if needed
                if "backups" in data and "integrations" not in data:
                    _LOG.info("Migrating backup file to new format")
                    return {
                        "settings": data.get("settings", {}),
                        "integrations": data.get("backups", {}),
                        "backup_timestamp": data.get("last_updated"),
                        "version": "1.0",
                    }
                # Ensure all required keys exist
                return data
        except (json.JSONDecodeError, OSError) as e:
            _LOG.error("Failed to load backups file: %s", e)
    return {"version": "2.0", "remotes": {}, "shared": {}}


def _save_backups(data: dict[str, Any]) -> bool:
    """Save the backup data to disk."""
    try:
        with open(BACKUP_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        return True
    except OSError as e:
        _LOG.error("Failed to save backups file: %s", e)
        return False


def _extract_first_choice_id(setup_response: dict[str, Any]) -> str | None:
    """
    Extract the first dropdown choice ID from a setup response.

    The response structure has:
    require_user_action.input.settings[0].field.dropdown.value

    :param setup_response: The response from start_setup()
    :return: The choice ID or None if not found
    """
    try:
        settings = setup_response.get("require_user_action", {}).get("input", {}).get("settings", [])
        for setting in settings:
            if setting.get("id") == "choice":
                dropdown = setting.get("field", {}).get("dropdown", {})
                return dropdown.get("value")
        return None
    except (KeyError, TypeError, IndexError) as e:
        _LOG.warning("Failed to extract choice ID: %s", e)
        return None


def _extract_backup_data(setup_response: dict[str, Any]) -> str | None:
    """
    Extract the backup_data textarea content from a setup response.

    The response structure has:
    require_user_action.input.settings[].field.textarea.value
    where setting.id == "backup_data"

    :param setup_response: The response from send_setup_input()
    :return: The backup data string or None if not found
    """
    try:
        settings = setup_response.get("require_user_action", {}).get("input", {}).get("settings", [])
        for setting in settings:
            if setting.get("id") == "backup_data":
                textarea = setting.get("field", {}).get("textarea", {})
                return textarea.get("value")
        return None
    except (KeyError, TypeError) as e:
        _LOG.warning("Failed to extract backup data: %s", e)
        return None


async def backup_integration(
    client: CoreAPI,
    driver_id: str,
    save_to_file: bool = True,
    remote_id: str | None = None,
) -> str | None:
    """
    Backup an integration's configuration.

    This performs the full backup flow:
    1. Start setup with reconfigure=true
    2. Extract the first choice ID from the dropdown
    3. Send backup action request
    4. Extract and return the backup data

    A driver built on the Rust SDK uses its own flow, see the module docstring.

    :param client: The Remote CoreAPI instance
    :param driver_id: The driver ID to backup
    :param save_to_file: Whether to save to integration_backups.json
    :param remote_id: Remote identifier for namespacing backups
    :return: The backup data string, or None if backup failed
    """
    _LOG.info("Starting backup for integration: %s", driver_id)

    try:
        if await _uses_sdk_setup(client, driver_id):
            sdk_backup = await _backup_sdk_driver(client, driver_id)
            if sdk_backup is None:
                return None
            return _store_backup(driver_id, sdk_backup, save_to_file, remote_id)

        # Step 1: Start the setup flow (this just initiates setup mode)
        start_response = await client.post_integration_setup(
            {"driver_id": driver_id, "reconfigure": True, "setup_data": {}}
        )
        if not start_response:
            _LOG.error("No response from start_setup for %s", driver_id)
            return None

        _LOG.debug("Start setup response: %s", start_response)

        # Brief pause before next request
        await asyncio.sleep(API_DELAY)

        # Step 2: Get the setup page with choices
        setup_response: dict[str, Any] | None = await client.get_integration_setup(driver_id)
        if not setup_response:
            _LOG.error("No response from get_setup for %s", driver_id)
            return None

        _LOG.debug("Get setup response: %s", setup_response)

        # Brief pause before next request
        await asyncio.sleep(API_DELAY)

        # Step 3: Extract the first choice ID
        choice_id = _extract_first_choice_id(setup_response)
        if not choice_id:
            _LOG.warning(
                "No choice ID found in setup response for %s. Integration may not support backup.",
                driver_id,
            )
            # Try to cancel the setup flow
            await client.delete_integration_setup(driver_id)
            return None

        _LOG.debug("Found choice ID: %s", choice_id)

        # Step 4: Send the backup action
        input_values = {
            "choice": choice_id,
            "action": "backup",
            "backup_data": "[]",  # Empty initial value
        }
        backup_response = await client.put_integration_setup(driver_id, input_values)
        if not backup_response:
            _LOG.error("No response from backup request for %s", driver_id)
            await client.delete_integration_setup(driver_id)
            return None

        _LOG.debug("Backup PUT response: %s", backup_response)

        # Step 5: Poll for the updated setup page with backup data.
        # The integration may take a moment to process (e.g. connecting to the device
        # to gather config). We poll until state == WAIT_USER_ACTION with backup_data
        # present, rather than relying on a single fixed-delay GET which can fire before
        # the integration has finished and receive state == SETUP instead.
        _POLL_INTERVAL = API_DELAY  # seconds between polls
        _POLL_TIMEOUT = 15  # seconds total before giving up
        _poll_start = time.monotonic()
        setup_response = None
        backup_data = None

        while time.monotonic() - _poll_start < _POLL_TIMEOUT:
            await asyncio.sleep(_POLL_INTERVAL)
            poll_response = await client.get_integration_setup(driver_id)
            if not poll_response:
                _LOG.error("No response from get_setup after backup for %s", driver_id)
                await client.delete_integration_setup(driver_id)
                return None

            _LOG.debug("Get setup response (with backup data): %s", poll_response)

            # Check if the integration has transitioned to WAIT_USER_ACTION
            # with backup_data ready
            if poll_response.get("state") == "WAIT_USER_ACTION":
                backup_data = _extract_backup_data(poll_response)
                if backup_data:
                    setup_response = poll_response
                    break
                # WAIT_USER_ACTION but no backup_data yet — keep polling
            elif poll_response.get("state") not in ("SETUP", "WAIT_USER_ACTION"):
                # Unexpected terminal state — abort
                _LOG.warning(
                    "Unexpected setup state '%s' while waiting for backup data for %s",
                    poll_response.get("state"),
                    driver_id,
                )
                await client.delete_integration_setup(driver_id)
                return None

        # Step 6: Extract the backup data
        if not backup_data:
            _LOG.warning(
                "No backup data found in response for %s after %.1fs",
                driver_id,
                time.monotonic() - _poll_start,
            )
            await client.delete_integration_setup(driver_id)
            return None

        _LOG.debug("Successfully extracted backup data for %s", driver_id)

        # Complete the setup flow (we're done)
        await client.delete_integration_setup(driver_id)
        _LOG.debug("Completed setup flow for %s", driver_id)

        # Brief pause after completing setup
        await asyncio.sleep(API_DELAY)

        return _store_backup(driver_id, backup_data, save_to_file, remote_id)

    except UnfurledError as e:
        _LOG.error("API error during backup of %s: %s", driver_id, e)
        try:
            await client.delete_integration_setup(driver_id)
            await asyncio.sleep(API_DELAY)  # Brief pause after cleanup
        except UnfurledError:
            pass
        return None


def _store_backup(driver_id: str, backup_data: str, save_to_file: bool, remote_id: str | None) -> str:
    """Save the backup if requested and return it."""
    if save_to_file:
        if save_backup(driver_id, backup_data, remote_id):
            _LOG.info("Backup for '%s' completed successfully", driver_id)
        else:
            _LOG.warning("Backup for '%s' extracted but failed to save to file", driver_id)
    return backup_data


def _page_settings(setup_response: dict[str, Any]) -> list[dict[str, Any]]:
    """Return the settings on the page of a setup response."""
    user_action = setup_response.get("require_user_action")
    page = user_action.get("input") if isinstance(user_action, dict) else None
    settings = page.get("settings") if isinstance(page, dict) else None
    return [setting for setting in settings if isinstance(setting, dict)] if isinstance(settings, list) else []


def _find_setting(setup_response: dict[str, Any], field_id: str) -> dict[str, Any] | None:
    """Return the setting with the given id on the page of a setup response."""
    return next((s for s in _page_settings(setup_response) if s.get("id") == field_id), None)


def _field_value(setting: dict[str, Any], kind: str, key: str) -> Any:
    """Return ``setting.field.<kind>.<key>``, or None when a level is missing."""
    field = setting.get("field")
    value = field.get(kind) if isinstance(field, dict) else None
    return value.get(key) if isinstance(value, dict) else None


async def _uses_sdk_setup(client: CoreAPI, driver_id: str) -> bool:
    """Return whether the driver's intro page has the advanced setup checkbox of the Rust SDK.

    If the driver can't be read, the choice flow is used.
    """
    try:
        driver = await client.get_driver(driver_id)
    except UnfurledError as e:
        _LOG.warning("Could not read driver %s, using the choice flow for its backup: %s", driver_id, e)
        return False
    schema = driver.get("setup_data_schema") if isinstance(driver, dict) else None
    settings = schema.get("settings") if isinstance(schema, dict) else None
    return isinstance(settings, list) and any(
        isinstance(setting, dict) and setting.get("id") == SDK_EXPERT_FIELD for setting in settings
    )


async def _wait_for_setting(client: CoreAPI, driver_id: str, field_id: str) -> dict[str, Any] | None:
    """Poll the setup until it waits for the user on a page with the given field, and return that field.

    A page without the field is polled again, since it may still be the previous page.
    Return None if the field does not show in time, the setup ends or a response is empty.
    """
    start = time.monotonic()
    setting_ids: list[Any] = []
    while time.monotonic() - start < SETUP_PAGE_TIMEOUT:
        await asyncio.sleep(API_DELAY)
        response = await client.get_integration_setup(driver_id)
        if not response:
            _LOG.error("No response from get_setup for %s while waiting for %s", driver_id, field_id)
            return None
        state = response.get("state")
        if state == "WAIT_USER_ACTION":
            if (setting := _find_setting(response, field_id)) is not None:
                return setting
            setting_ids = [s.get("id") for s in _page_settings(response)]
        elif state != "SETUP":
            _LOG.warning(
                "Unexpected setup state '%s' while waiting for %s for %s",
                state,
                field_id,
                driver_id,
            )
            return None
    _LOG.warning(
        "Setup of %s showed no field %s after %.1fs (last page fields: %s)",
        driver_id,
        field_id,
        time.monotonic() - start,
        setting_ids,
    )
    return None


async def _backup_sdk_driver(client: CoreAPI, driver_id: str) -> str | None:
    """Run the backup of a Rust SDK driver and return the backup text, or None on failure."""
    try:
        start_response = await client.post_integration_setup(
            {"driver_id": driver_id, "reconfigure": True, "setup_data": {SDK_EXPERT_FIELD: "true"}}
        )
    except UnfurledError as e:
        _LOG.error("API error starting the backup of %s: %s", driver_id, e)
        return None
    if not start_response:
        _LOG.error("No response from start_setup for %s", driver_id)
        return None

    try:
        menu = await _wait_for_setting(client, driver_id, SDK_ACTION_FIELD)
        if menu is None:
            return None
        items = _field_value(menu, "dropdown", "items")
        if not any(
            isinstance(item, dict) and item.get("id") == SDK_BACKUP_ACTION
            for item in (items if isinstance(items, list) else [])
        ):
            _LOG.warning("Setup menu of %s offers no backup (no configured device?)", driver_id)
            return None

        await asyncio.sleep(API_DELAY)
        if not await client.put_integration_setup(driver_id, {SDK_ACTION_FIELD: SDK_BACKUP_ACTION}):
            _LOG.error("No response from backup request for %s", driver_id)
            return None

        page = await _wait_for_setting(client, driver_id, SDK_CONFIG_FIELD)
        if page is None:
            return None
        backup_data = _field_value(page, "textarea", "value")
        if not isinstance(backup_data, str) or not backup_data:
            _LOG.warning("Backup page of %s has no backup text", driver_id)
            return None
        _LOG.debug("Successfully extracted backup data for %s", driver_id)
        return backup_data
    except UnfurledError as e:
        _LOG.error("API error during backup of %s: %s", driver_id, e)
        return None
    finally:
        try:
            await client.delete_integration_setup(driver_id)
        except UnfurledError as e:
            _LOG.warning("Failed to end the setup of %s after backup: %s", driver_id, e)
        await asyncio.sleep(API_DELAY)


def _clean_backup_data(raw_data: str) -> str:
    """
    Clean backup data by parsing and reformatting JSON.

    Removes escape characters and control data, ensuring clean JSON output.

    :param raw_data: Raw backup data string (potentially with escape chars)
    :return: Clean, formatted JSON string
    """
    try:
        # First, try to parse as JSON in case it's already escaped
        parsed_data = json.loads(raw_data)
        # Re-serialize with clean formatting
        return json.dumps(parsed_data, indent=2, ensure_ascii=False)
    except json.JSONDecodeError:
        try:
            # If that fails, try to decode escape sequences manually
            # Handle common escape sequences
            cleaned = raw_data.replace("\\n", "\n").replace('\\"', '"').replace("\\\\", "\\")
            # Try to parse again
            parsed_data = json.loads(cleaned)
            return json.dumps(parsed_data, indent=2, ensure_ascii=False)
        except json.JSONDecodeError:
            # If all else fails, return the original data
            _LOG.warning("Could not parse backup data as JSON, saving raw data")
            return raw_data


def save_backup(driver_id: str, backup_data: str, remote_id: str | None = None) -> bool:
    """
    Save backup data for an integration to the backups file.

    :param driver_id: The driver ID
    :param backup_data: The raw backup data string
    :param remote_id: Remote identifier. If None, uses first available remote
    :return: True if saved successfully
    """
    # Clean the backup data before saving
    clean_data = _clean_backup_data(backup_data)

    backups = _load_backups()
    timestamp = datetime.now().isoformat()

    # Ensure v2.0 structure
    if backups.get("version") != "2.0":
        backups["version"] = "2.0"
    if "remotes" not in backups:
        backups["remotes"] = {}

    # Resolve remote_id
    if remote_id is None:
        remotes = backups.get("remotes", {})
        if remotes:
            remote_id = next(iter(remotes.keys()))
        else:
            _LOG.error("Cannot save backup - no remotes in backup file")
            return False

    # Ensure remote entry exists
    if remote_id not in backups["remotes"]:
        backups["remotes"][remote_id] = {"integrations": {}}
    if "integrations" not in backups["remotes"][remote_id]:
        backups["remotes"][remote_id]["integrations"] = {}

    # Save backup to remote's integrations
    backups["remotes"][remote_id]["integrations"][driver_id] = {
        "data": clean_data,
        "timestamp": timestamp,
    }

    # Update backup_timestamp for this remote
    backups["remotes"][remote_id]["backup_timestamp"] = timestamp

    success = _save_backups(backups)
    if success:
        _LOG.debug(
            "Successfully saved backup for integration '%s' (remote: %s) at %s",
            driver_id,
            remote_id,
            timestamp,
        )
    else:
        _LOG.error("Failed to save backup for integration '%s'", driver_id)
    return success


def get_backup(driver_id: str, remote_id: str | None = None) -> str | None:
    """
    Get the stored backup data for an integration.

    :param driver_id: The driver ID
    :param remote_id: Remote identifier. If None, uses first available remote (backward compatibility)
    :return: The backup data string or None if not found
    """
    backups = _load_backups()

    # Check version to determine structure
    if backups.get("version") == "2.0":
        if remote_id is None:
            # Get first remote
            remotes = backups.get("remotes", {})
            if remotes:
                remote_id = next(iter(remotes.keys()))
            else:
                return None

        backup_entry = backups.get("remotes", {}).get(remote_id, {}).get("integrations", {}).get(driver_id)
    else:
        # Legacy v1.0 format
        backup_entry = backups.get("integrations", {}).get(driver_id)

    if backup_entry:
        return backup_entry.get("data")
    return None


def get_all_backups() -> dict[str, Any]:
    """
    Get all stored backups.

    :return: Dictionary with backup data keyed by driver_id
    """
    return _load_backups()


def delete_backup(driver_id: str, remote_id: str | None = None) -> bool:
    """
    Delete a stored backup for an integration.

    :param driver_id: The driver ID
    :param remote_id: Remote identifier. If None, uses first available remote (backward compatibility)
    :return: True if deleted (or didn't exist)
    """
    backups = _load_backups()

    # Check version to determine structure
    if backups.get("version") == "2.0":
        if remote_id is None:
            # Get first remote
            remotes = backups.get("remotes", {})
            if remotes:
                remote_id = next(iter(remotes.keys()))
            else:
                return True

        if driver_id in backups.get("remotes", {}).get(remote_id, {}).get("integrations", {}):
            del backups["remotes"][remote_id]["integrations"][driver_id]
            return _save_backups(backups)
    else:
        # Legacy v1.0 format
        if driver_id in backups.get("integrations", {}):
            del backups["integrations"][driver_id]
            return _save_backups(backups)

    return True


async def backup_all_integrations(
    client: CoreAPI,
    include_settings: bool = True,
    remote_id: str | None = None,
) -> dict[str, bool]:
    """
    Backup all installed custom integrations and optionally settings.

    :param client: The Remote CoreAPI instance
    :param include_settings: Whether to include settings in the backup
    :param remote_id: Remote identifier for the backup
    :return: Dictionary of driver_id -> success boolean
    """
    results = {}

    try:
        # Get all drivers
        drivers = await client.get_drivers()

        for driver in drivers:
            driver_id = driver.get("driver_id")
            driver_type = driver.get("driver_type", "")

            # Only backup CUSTOM integrations (installed on remote)
            if driver_type != "CUSTOM":
                continue

            if not driver_id:
                continue

            _LOG.info("Backing up integration: %s", driver_id)
            backup_data = await backup_integration(client, driver_id, save_to_file=True, remote_id=remote_id)
            results[driver_id] = backup_data is not None

            # Pause between integrations to avoid overwhelming the remote
            await asyncio.sleep(API_DELAY * 2)

        # Save settings to backup file if requested
        if include_settings:
            settings = Settings.load(remote_id=remote_id)
            backups = _load_backups()
            backups["settings"] = settings.to_dict()
            _save_backups(backups)
            _LOG.info("Saved settings to backup file")

    except UnfurledError as e:
        _LOG.error("Failed to get drivers for backup: %s", e)

    return results
