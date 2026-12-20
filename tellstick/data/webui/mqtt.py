"""MQTT bridge: exposes TellStick devices to Home Assistant via MQTT discovery.

This is the ONLY Home Assistant integration path for the 3.x add-on. Devices
added/edited/removed in the web UI appear/disappear in Home Assistant through
retained MQTT discovery messages; commands from HA arrive on command topics and
are applied through the telldus backend; RF remote presses (device events) are
published back as state.

paho-mqtt (1.x API) is imported lazily and defensively: if it is missing (e.g.
local development without the package) the bridge reports state "unavailable"
and the rest of the app keeps working. Stdlib + paho only, Python 3.9+.
"""

import json
import os
import re
import sys
import threading

DISCOVERY_PREFIX = "homeassistant"
BRIDGE_STATE_TOPIC = "tellstick/bridge/state"
# Seconds between broker lookups while none is registered (doubles up to max).
RESOLVE_RETRY_MIN = 5
RESOLVE_RETRY_MAX = 60
ORIGIN = {
    "name": "tellstick-addon",
    "support_url": "https://github.com/nsg/tellstick",
}


def _log(msg):
    sys.stderr.write("mqtt: %s\n" % msg)


def _device_component(device):
    """"light" for dim-capable devices (json schema), else "switch"."""
    methods = device.get("methods") or {}
    return "light" if methods.get("dim") else "switch"


# Transliteration of common European diacritics to ASCII, mirroring how Home
# Assistant slugifies a name into an entity id. Keys are lowercase; slugify()
# lowercases before looking them up.
_TRANSLIT = {
    "å": "a", "ä": "a", "à": "a", "á": "a", "â": "a",
    "ã": "a",
    "ö": "o", "ò": "o", "ó": "o", "ô": "o", "õ": "o",
    "ø": "o",
    "ü": "u", "ù": "u", "ú": "u", "û": "u",
    "é": "e", "è": "e", "ê": "e", "ë": "e",
    "í": "i", "ì": "i", "î": "i", "ï": "i",
    "ñ": "n", "ç": "c", "ý": "y", "ÿ": "y",
    "æ": "ae", "ß": "ss", "þ": "th", "ð": "d",
}

_NON_SLUG = re.compile(r"[^a-z0-9]+")


def slugify(name, fallback=""):
    """Slugify a name the way Home Assistant derives an entity id.

    Lowercases, transliterates common European diacritics to ASCII, collapses
    every run of other characters to a single underscore, and strips leading /
    trailing underscores. Returns ``fallback`` when nothing usable remains.
    """
    text = "".join(_TRANSLIT.get(ch, ch) for ch in (name or "").lower())
    slug = _NON_SLUG.sub("_", text).strip("_")
    return slug or fallback


def device_entity_id(device):
    """Deterministic HA entity id a device gets at first discovery."""
    component = _device_component(device)
    slug = slugify(device.get("name"),
                   fallback="tellstick_%s" % device.get("id"))
    return "%s.%s" % (component, slug)


def sensor_entity_id(name, kind):
    """Deterministic HA entity id a registered sensor reading gets, from its
    user-chosen name: ``sensor.<slugify(name)>_<kind>``."""
    slug = slugify(name, fallback="tellstick_sensor")
    return "sensor.%s_%s" % (slug, kind)


def _as_number(value):
    """Coerce a sensor reading to a JSON float, leaving non-numeric as-is."""
    if isinstance(value, (int, float)):
        return value
    try:
        return float(value)
    except (ValueError, TypeError):
        return value


def _device_model_str(device):
    protocol = device.get("protocol") or ""
    model = device.get("model")
    if model:
        return "%s/%s" % (protocol, model)
    return protocol


class MqttBridge(object):
    """Bridges the telldus backend and an MQTT broker for HA discovery."""

    def __init__(self, backend, supervisor, registry, version=None):
        self.backend = backend
        self.supervisor = supervisor
        self.registry = registry
        self.version = version
        self.origin = dict(ORIGIN)
        if version:
            self.origin["sw_version"] = version
        self._paho = None
        self._client = None
        self._connected = False
        self._configured = False
        self._lock = threading.Lock()
        self._stop = threading.Event()

    # -- public status -----------------------------------------------------

    def status(self):
        """One of: connected | connecting | unavailable."""
        if not self._configured:
            return "unavailable"
        return "connected" if self._connected else "connecting"

    # -- startup -----------------------------------------------------------

    def start(self):
        """Resolve the broker, connect, and wire up backend listeners.

        Safe to call unconditionally: on any failure the bridge simply stays
        "unavailable" and the rest of the app keeps running. The broker add-on
        only registers with the Supervisor once it is up, which may be after
        this add-on starts, so a failed lookup is retried in the background.
        """
        try:
            import paho.mqtt.client as mqtt  # noqa: WPS433 (lazy import)
        except Exception as exc:  # noqa: BLE001
            _log("paho-mqtt not available (%s); MQTT bridge disabled" % exc)
            return
        self._paho = mqtt

        # Backend state changes -> MQTT (registered before connect; publishing
        # is gated on an active connection).
        self.backend.add_device_listener(self._on_device_event)
        if hasattr(self.backend, "sensors"):
            self.backend.sensors.add_listener(self._on_sensor_event)

        if self._try_start():
            return
        if not self.supervisor.available:
            _log("no MQTT broker configured; bridge unavailable")
            return
        _log("no MQTT broker available yet; will keep checking")
        threading.Thread(target=self._retry_start, name="mqtt-resolve",
                         daemon=True).start()

    def _try_start(self):
        """Look up the broker and connect; False if there is none (yet)."""
        try:
            config = self._resolve_broker()
        except Exception as exc:  # noqa: BLE001
            _log("broker lookup failed: %s" % exc)
            return False
        if not config:
            return False
        self._configured = True
        self._connect(config)
        return True

    def _retry_start(self):
        delay = RESOLVE_RETRY_MIN
        while not self._stop.wait(delay):
            if self._try_start():
                return
            delay = min(delay * 2, RESOLVE_RETRY_MAX)

    def _resolve_broker(self):
        """Return a broker config dict or None.

        Environment overrides (MQTT_HOST/PORT/USERNAME/PASSWORD) win so local
        tests can point at a broker without a Supervisor; otherwise the
        Supervisor services API is queried.
        """
        env_host = os.environ.get("MQTT_HOST")
        if env_host:
            return {
                "host": env_host,
                "port": int(os.environ.get("MQTT_PORT", "1883")),
                "ssl": os.environ.get("MQTT_SSL", "").lower() in ("1", "true"),
                "username": os.environ.get("MQTT_USERNAME") or None,
                "password": os.environ.get("MQTT_PASSWORD") or None,
                "protocol": os.environ.get("MQTT_PROTOCOL", "3.1.1"),
            }
        data = self.supervisor.mqtt_service()
        if not data:
            return None
        host = data.get("host")
        port = data.get("port")
        if not host or not port:
            _log("MQTT service info missing host/port")
            return None
        return {
            "host": str(host),
            "port": int(port),
            "ssl": bool(data.get("ssl", False)),
            "username": data.get("username") or None,
            "password": data.get("password") or None,
            "protocol": str(data.get("protocol") or "3.1.1"),
        }

    def _connect(self, config):
        mqtt = self._paho
        proto = mqtt.MQTTv31 if config["protocol"] == "3.1" else mqtt.MQTTv311
        client = mqtt.Client(protocol=proto)
        if config["username"]:
            client.username_pw_set(config["username"], config["password"])
        if config["ssl"]:
            try:
                client.tls_set()
            except Exception as exc:  # noqa: BLE001
                _log("tls_set failed: %s" % exc)
        client.will_set(BRIDGE_STATE_TOPIC, "offline", qos=1, retain=True)
        client.on_connect = self._on_connect
        client.on_message = self._on_message
        client.on_disconnect = self._on_disconnect
        client.reconnect_delay_set(min_delay=1, max_delay=120)
        self._client = client
        try:
            client.connect_async(config["host"], config["port"], keepalive=60)
            client.loop_start()
            _log("connecting to broker %s:%d"
                 % (config["host"], config["port"]))
        except Exception as exc:  # noqa: BLE001
            _log("connect failed: %s" % exc)

    def close(self):
        self._stop.set()
        if self._client is not None:
            try:
                self._publish(BRIDGE_STATE_TOPIC, "offline", retain=True)
                self._client.loop_stop()
                self._client.disconnect()
            except Exception:
                pass

    # -- paho callbacks (1.x signatures) -----------------------------------

    def _on_connect(self, client, userdata, flags, rc):
        if rc != 0:
            _log("connect refused (rc=%s)" % rc)
            self._connected = False
            return
        self._connected = True
        _log("connected")
        try:
            client.publish(BRIDGE_STATE_TOPIC, "online", qos=1, retain=True)
            client.subscribe("tellstick/+/set", qos=1)
            client.subscribe("%s/status" % DISCOVERY_PREFIX, qos=1)
            self.publish_all()
        except Exception as exc:  # noqa: BLE001
            _log("on_connect publish failed: %s" % exc)

    def _on_disconnect(self, client, userdata, rc):
        self._connected = False
        _log("disconnected (rc=%s); will reconnect" % rc)

    def _on_message(self, client, userdata, msg):
        try:
            topic = msg.topic
            payload = msg.payload.decode("utf-8", "replace") if msg.payload \
                else ""
            if topic == "%s/status" % DISCOVERY_PREFIX:
                if payload.strip().lower() == "online":
                    _log("home assistant online; republishing")
                    self.publish_all()
                return
            parts = topic.split("/")
            # tellstick/<id>/set
            if len(parts) == 3 and parts[0] == "tellstick" \
                    and parts[2] == "set":
                self._handle_command(parts[1], payload)
        except Exception as exc:  # noqa: BLE001
            _log("on_message error: %s" % exc)

    # -- command handling --------------------------------------------------

    def _handle_command(self, id_str, payload):
        try:
            dev_id = int(id_str)
        except (ValueError, TypeError):
            return
        device = self.backend.get_device(dev_id)
        if device is None:
            _log("command for unknown device %s" % id_str)
            return
        _log("command %r for device %d (%s)"
             % (payload, dev_id, device.get("name") or "?"))

        if _device_component(device) == "light":
            self._handle_light_command(dev_id, payload)
        else:
            self._handle_switch_command(dev_id, payload)
        # The backend fires a device event on the action, which publishes the
        # resulting state; no explicit state publish needed here.

    def _handle_switch_command(self, dev_id, payload):
        val = payload.strip().upper()
        if val == "ON":
            self._action(dev_id, "on")
        elif val == "OFF":
            self._action(dev_id, "off")

    def _handle_light_command(self, dev_id, payload):
        try:
            data = json.loads(payload)
        except (ValueError, TypeError):
            # Tolerate a bare ON/OFF on a light command topic too.
            self._handle_switch_command(dev_id, payload)
            return
        if not isinstance(data, dict):
            return
        if "brightness" in data and data.get("state", "ON") != "OFF":
            try:
                level = int(data["brightness"])
            except (ValueError, TypeError):
                return
            level = max(0, min(255, level))
            self._action(dev_id, "dim", level)
            return
        state = str(data.get("state", "")).upper()
        if state == "OFF":
            self._action(dev_id, "off")
        elif state == "ON":
            self._action(dev_id, "on")

    def _action(self, dev_id, action, value=None):
        try:
            self.backend.action(dev_id, action, value)
        except Exception as exc:  # noqa: BLE001
            _log("action %s on %d failed: %s" % (action, dev_id, exc))

    # -- backend event listeners -------------------------------------------

    def _on_device_event(self, device_id, lastcmd, dimvalue):
        if not self._connected:
            return
        device = self.backend.get_device(device_id)
        if device is not None:
            self._publish_state(device)

    def _on_sensor_event(self, protocol, model, sensor_id, data):
        if not self._connected:
            return
        # Only registered ("added to HA") sensors are published.
        entry = self.registry.get(protocol, model, sensor_id)
        if entry is not None:
            self._publish_sensor(entry, data)

    # -- publishing helpers ------------------------------------------------

    def _publish(self, topic, payload, retain=True, qos=1):
        if self._client is None:
            return
        if isinstance(payload, (dict, list)):
            payload = json.dumps(payload)
        try:
            self._client.publish(topic, payload, qos=qos, retain=retain)
        except Exception as exc:  # noqa: BLE001
            _log("publish to %s failed: %s" % (topic, exc))

    # -- device discovery / state ------------------------------------------

    @staticmethod
    def _config_topic(component, dev_id):
        return "%s/%s/tellstick/%s/config" % (DISCOVERY_PREFIX, component,
                                              dev_id)

    @staticmethod
    def _state_topic(dev_id):
        return "tellstick/%s/state" % dev_id

    @staticmethod
    def _command_topic(dev_id):
        return "tellstick/%s/set" % dev_id

    def _discovery_payload(self, device):
        dev_id = device["id"]
        component = _device_component(device)
        base = {
            # The entity is the device's main (only) feature: a null name makes
            # it take the device name instead of "<device> <device>".
            "name": None,
            "unique_id": "tellstick_%s" % dev_id,
            # Suggest the entity id HA assigns at first creation, matching what
            # the web UI displays as a copyable string.
            "default_entity_id": device_entity_id(device),
            "state_topic": self._state_topic(dev_id),
            "command_topic": self._command_topic(dev_id),
            "availability_topic": BRIDGE_STATE_TOPIC,
            "device": {
                "identifiers": ["tellstick_%s" % dev_id],
                "name": device.get("name") or ("Device %s" % dev_id),
                "manufacturer": "Telldus",
                "model": _device_model_str(device),
            },
            "origin": self.origin,
        }
        if component == "light":
            base["schema"] = "json"
            base["brightness"] = True
            base["brightness_scale"] = 255
            base["supported_color_modes"] = ["brightness"]
        return component, base

    def publish_device_discovery(self, device):
        component, payload = self._discovery_payload(device)
        self._publish(self._config_topic(component, device["id"]), payload)

    def _publish_state(self, device):
        dev_id = device["id"]
        state = device.get("state") or {}
        lastcmd = state.get("lastcmd")
        dimvalue = state.get("dimvalue")
        topic = self._state_topic(dev_id)
        if _device_component(device) == "light":
            if lastcmd == "dim":
                level = dimvalue if dimvalue is not None else 0
                if level <= 0:
                    payload = {"state": "OFF", "brightness": 0,
                               "color_mode": "brightness"}
                else:
                    payload = {"state": "ON", "brightness": level,
                               "color_mode": "brightness"}
            elif lastcmd == "on":
                payload = {"state": "ON", "brightness": 255,
                           "color_mode": "brightness"}
            else:
                payload = {"state": "OFF"}
            self._publish(topic, payload)
        else:
            self._publish(topic, "ON" if lastcmd == "on" else "OFF")

    # -- sensor discovery / state ------------------------------------------

    @staticmethod
    def _sensor_base_id(entry):
        return "%s_%s" % (entry["protocol"], entry["sensor_id"])

    @staticmethod
    def _sensor_state_topic(base_id):
        return "tellstick/sensor/%s/state" % base_id

    @staticmethod
    def _sensor_config_topic(base_id, kind):
        return "%s/sensor/tellstick/%s_%s/config" % (
            DISCOVERY_PREFIX, base_id, kind)

    def _publish_sensor(self, entry, data):
        """Publish discovery (for each reading kind present) + state for one
        registered sensor. ``entry`` is a registry dict with the user name."""
        base_id = self._sensor_base_id(entry)
        name = entry["name"]
        state_topic = self._sensor_state_topic(base_id)
        device_block = {
            "identifiers": ["tellstick_sensor_%s" % base_id],
            "name": name,
            "manufacturer": "Telldus",
        }
        specs = (
            ("temperature", "temperature", "°C"),
            ("humidity", "humidity", "%"),
        )
        for kind, device_class, unit in specs:
            if kind not in data:
                continue
            config = {
                "name": kind.capitalize(),
                # unique_id stays keyed on protocol/sensor_id so renaming the
                # HA device does not spawn new entities.
                "unique_id": "tellstick_sensor_%s_%s" % (base_id, kind),
                "default_entity_id": sensor_entity_id(name, kind),
                "device_class": device_class,
                "state_class": "measurement",
                "unit_of_measurement": unit,
                "value_template": "{{ value_json.%s }}" % kind,
                "state_topic": state_topic,
                "availability_topic": BRIDGE_STATE_TOPIC,
                "device": device_block,
                "origin": self.origin,
            }
            self._publish(self._sensor_config_topic(base_id, kind), config)
        self._publish(state_topic,
                      {k: _as_number(v) for k, v in data.items()})

    # -- full sync ---------------------------------------------------------

    def publish_all(self):
        """Publish discovery + state for every device and registered sensor."""
        try:
            devices = self.backend.list_devices()
        except Exception as exc:  # noqa: BLE001
            _log("list_devices failed: %s" % exc)
            devices = []
        for device in devices:
            self.publish_device_discovery(device)
            self._publish_state(device)
        # Only sensors the user added to HA are published; look up each one's
        # latest reading (empty when nothing has been heard since restart).
        try:
            seen = self.backend.get_sensors()
        except Exception:
            seen = []
        latest = {}
        for sensor in seen:
            key = self.registry.key(
                sensor.get("protocol"), sensor.get("model"),
                sensor.get("sensor_id"))
            latest[key] = sensor.get("data") or {}
        for entry in self.registry.list():
            key = self.registry.key(
                entry["protocol"], entry.get("model"), entry["sensor_id"])
            self._publish_sensor(entry, latest.get(key) or {})

    # -- CRUD hooks (called from app.py) -----------------------------------

    def device_added(self, device):
        if not self._connected:
            return
        self.publish_device_discovery(device)
        self._publish_state(device)

    def device_updated(self, device, old_device=None):
        if not self._connected:
            return
        new_component = _device_component(device)
        if old_device is not None:
            old_component = _device_component(old_device)
            if old_component != new_component:
                # Component moved (switch<->light): clear the stale config so
                # HA removes the old entity before the new one is published.
                self._publish(
                    self._config_topic(old_component, device["id"]), "")
        self.publish_device_discovery(device)
        self._publish_state(device)

    def device_removed(self, device):
        if not self._connected:
            return
        component = _device_component(device)
        # Empty retained payload removes the entity + device in HA.
        self._publish(self._config_topic(component, device["id"]), "")
        # Clear the retained state topic too.
        self._publish(self._state_topic(device["id"]), "")

    # -- sensor CRUD hooks (called from app.py) ----------------------------

    def sensor_added(self, entry, data):
        """Publish discovery + latest known state for a just-added sensor."""
        if not self._connected:
            return
        self._publish_sensor(entry, data or {})

    def sensor_updated(self, entry, data):
        """Republish discovery (renamed sensor) with the latest known state."""
        if not self._connected:
            return
        self._publish_sensor(entry, data or {})

    def sensor_removed(self, entry):
        if not self._connected:
            return
        base_id = self._sensor_base_id(entry)
        # Empty retained payloads remove both possible entities + the device.
        for kind in ("temperature", "humidity"):
            self._publish(self._sensor_config_topic(base_id, kind), "")
        self._publish(self._sensor_state_topic(base_id), "")
