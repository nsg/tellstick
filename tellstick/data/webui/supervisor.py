"""Supervisor API client for reading and writing add-on options.

Stdlib urllib only. Python 3.9 compatible.
"""

import json
import os
import urllib.error
import urllib.request

_BASE = "http://supervisor"
_INFO_URL = _BASE + "/addons/self/info"
_OPTIONS_URL = _BASE + "/addons/self/options"
_MQTT_SERVICE_URL = _BASE + "/services/mqtt"

# Top-level option keys a device entry may carry (schema-flat form).
_FLAT_PARAM_KEYS = ("house", "unit", "code", "fade", "system", "units")


class Supervisor(object):
    def __init__(self, token=None):
        self.token = token or os.environ.get("SUPERVISOR_TOKEN")

    @property
    def available(self):
        return bool(self.token)

    # -- HTTP --------------------------------------------------------------

    def _request(self, url, method="GET", body=None):
        data = None
        headers = {"Authorization": "Bearer %s" % self.token}
        if body is not None:
            data = json.dumps(body).encode("utf-8")
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(url, data=data, headers=headers,
                                     method=method)
        with urllib.request.urlopen(req, timeout=10) as resp:
            payload = resp.read().decode("utf-8")
        return json.loads(payload) if payload else {}

    # -- options -----------------------------------------------------------

    def read_options(self):
        """Return the add-on's current options dict, or None on failure."""
        if not self.available:
            return None
        try:
            result = self._request(_INFO_URL)
        except (urllib.error.URLError, OSError, ValueError):
            return None
        data = result.get("data") or {}
        return data.get("options") or {}

    def mqtt_service(self):
        """Return the MQTT broker connection info dict, or None.

        Queries the Supervisor services API (`GET /services/mqtt`). The
        `services: ["mqtt:want"]` declaration in config.yaml grants access.
        Returns the `data` dict (host, port, ssl, username, password,
        protocol) or None when unavailable/not configured.
        """
        if not self.available:
            return None
        try:
            result = self._request(_MQTT_SERVICE_URL)
        except (urllib.error.URLError, OSError, ValueError):
            return None
        data = result.get("data")
        return data or None

    def write_options(self, devices, sensors):
        """Persist the device and sensor registries to add-on options.

        `devices` is the API-shaped list (nested `parameters`) and `sensors` is
        the registry list; both are flattened into the schema form here. They
        are written in a single POST so one key can never clobber the other.
        Returns True on success, False otherwise.
        """
        if not self.available:
            return False
        flat_devices = [device_to_option(d) for d in devices]
        flat_sensors = [sensor_to_option(s) for s in sensors]
        try:
            self._request(_OPTIONS_URL, method="POST",
                          body={"options": {"devices": flat_devices,
                                            "sensors": flat_sensors}})
            return True
        except (urllib.error.URLError, OSError, ValueError):
            return False


def device_to_option(device):
    """Flatten an API device dict into a schema-compliant options entry."""
    entry = {
        "id": int(device["id"]),
        "name": str(device["name"]),
        "protocol": str(device["protocol"]),
    }
    model = device.get("model")
    if model:
        entry["model"] = str(model)
    parameters = device.get("parameters") or {}
    for key in _FLAT_PARAM_KEYS:
        value = parameters.get(key)
        if value is not None and value != "":
            entry[key] = str(value)
    return entry


def sensor_to_option(sensor):
    """Flatten a registry sensor dict into a schema-compliant options entry."""
    entry = {
        "protocol": str(sensor["protocol"]),
        "sensor_id": int(sensor["sensor_id"]),
        "name": str(sensor["name"]),
    }
    model = sensor.get("model")
    if model:
        entry["model"] = str(model)
    return entry
