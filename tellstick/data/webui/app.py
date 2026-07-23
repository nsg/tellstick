#!/usr/bin/env python3
"""TellStick add-on Ingress web UI backend.

http.server based, stdlib only, Python 3.9 compatible. Serves a static SPA and
a small JSON REST API for managing TellStick devices via libtelldus-core (or a
MockBackend). All API paths are relative to the ingress root; Ingress strips its
prefix so this app sees clean paths (/, /app.js, /api/...).
"""

import json
import os
import posixpath
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit, parse_qs

import telldus
from supervisor import Supervisor
from mqtt import MqttBridge, device_entity_id, sensor_entity_id

VERSION = "3.3.0"
PORT = int(os.environ.get("PORT", "8099"))

_HERE = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(_HERE, "static")

_CONTENT_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".ico": "image/x-icon",
    ".map": "application/json; charset=utf-8",
}

_PLACEHOLDER_HTML = (
    b"<!doctype html><html><head><meta charset='utf-8'>"
    b"<title>TellStick</title></head><body>"
    b"<h1>TellStick</h1><p>Web UI backend is running. "
    b"The static frontend has not been installed yet.</p>"
    b"</body></html>"
)

_VALID_ACTIONS = ("on", "off", "dim", "learn")

_SENSOR_KINDS = ("temperature", "humidity")


def _with_entity_id(device):
    """Return the device dict plus the HA entity id it gets at first creation."""
    return dict(device, entity_id=device_entity_id(device))


def _sensor_view(sensor, entry):
    """Merge a seen-sensor snapshot with its registry entry (or None).

    Adds ``added`` and, when the sensor has been added to HA, the user-chosen
    ``name`` and per-reading, name-based ``entity_ids``.
    """
    view = dict(sensor)
    view["added"] = entry is not None
    if entry is not None:
        name = entry["name"]
        view["name"] = name
        data = sensor.get("data") or {}
        view["entity_ids"] = {
            kind: sensor_entity_id(name, kind)
            for kind in _SENSOR_KINDS if kind in data
        }
    return view


class SensorRegistry(object):
    """Sensors the user has explicitly added to Home Assistant.

    Keyed by (protocol, model, sensor_id) to mirror telldus.SensorStore. Each
    entry is a dict {protocol, model, sensor_id, name}. This is an in-memory
    index; persistence is the caller's job (App.persist).
    """

    def __init__(self):
        self._lock = threading.Lock()
        self._by_key = {}

    @staticmethod
    def key(protocol, model, sensor_id):
        return (str(protocol), model or None, int(sensor_id))

    def load(self, entries):
        """Replace the registry from a persisted options list."""
        table = {}
        for raw in entries or []:
            try:
                protocol = str(raw["protocol"])
                sensor_id = int(raw["sensor_id"])
                name = str(raw["name"])
            except (KeyError, TypeError, ValueError):
                continue
            model = raw.get("model") or None
            table[(protocol, model, sensor_id)] = {
                "protocol": protocol, "model": model,
                "sensor_id": sensor_id, "name": name,
            }
        with self._lock:
            self._by_key = table

    def list(self):
        with self._lock:
            return [dict(e) for e in self._by_key.values()]

    def get(self, protocol, model, sensor_id):
        with self._lock:
            entry = self._by_key.get(self.key(protocol, model, sensor_id))
            return dict(entry) if entry else None

    def add(self, protocol, model, sensor_id, name):
        key = self.key(protocol, model, sensor_id)
        entry = {"protocol": key[0], "model": key[1],
                 "sensor_id": key[2], "name": name}
        with self._lock:
            self._by_key[key] = dict(entry)
        return entry

    def rename(self, protocol, model, sensor_id, name):
        key = self.key(protocol, model, sensor_id)
        with self._lock:
            entry = self._by_key.get(key)
            if entry is None:
                return None
            entry["name"] = name
            return dict(entry)

    def remove(self, protocol, model, sensor_id):
        key = self.key(protocol, model, sensor_id)
        with self._lock:
            return self._by_key.pop(key, None)


class App(object):
    """Holds backend + supervisor state shared across requests."""

    def __init__(self, backend, supervisor, registry, bridge=None):
        self.backend = backend
        self.supervisor = supervisor
        self.registry = registry
        self.bridge = bridge
        self._lock = threading.Lock()
        if backend.mock or not supervisor.available:
            self.save_mode = "memory"
        else:
            self.save_mode = "options"

    def persist(self):
        """Write the device list and sensor registry back to add-on options."""
        if self.backend.mock or not self.supervisor.available:
            self.save_mode = "memory"
            return
        devices = self.backend.list_devices()
        sensors = self.registry.list()
        if self.supervisor.write_options(devices, sensors):
            self.save_mode = "options"
        else:
            self.save_mode = "memory"

    def sensor_seen(self, protocol, model, sensor_id):
        """Return the seen-sensor snapshot for a key, or None if not heard."""
        want = self.registry.key(protocol, model, sensor_id)
        try:
            seen = self.backend.get_sensors()
        except Exception:  # noqa: BLE001
            return None
        for s in seen:
            got = self.registry.key(
                s.get("protocol"), s.get("model"), s.get("sensor_id"))
            if got == want:
                return s
        return None


class ApiError(Exception):
    def __init__(self, status, message):
        super(ApiError, self).__init__(message)
        self.status = status
        self.message = message


class Handler(BaseHTTPRequestHandler):
    server_version = "TellStickUI/" + VERSION
    protocol_version = "HTTP/1.1"

    # -- infra -------------------------------------------------------------

    @property
    def app(self):
        return self.server.app

    def log_message(self, fmt, *args):
        sys.stderr.write("%s - %s\n" % (self.address_string(), fmt % args))

    def log_request(self, code="-", size="-"):
        # Successful requests are noise in the add-on log; only log failures.
        try:
            if int(code) < 400:
                return
        except (TypeError, ValueError):
            pass
        BaseHTTPRequestHandler.log_request(self, code, size)

    def _send_json(self, status, payload):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store, no-cache, must-revalidate")
        self.send_header("Pragma", "no-cache")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _send_bytes(self, status, body, content_type, cache=True):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        if not cache:
            self.send_header("Cache-Control",
                             "no-store, no-cache, must-revalidate")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _read_body(self):
        length = int(self.headers.get("Content-Length") or 0)
        if length <= 0:
            return {}
        raw = self.rfile.read(length)
        if not raw:
            return {}
        try:
            data = json.loads(raw.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            raise ApiError(400, "invalid JSON body")
        if not isinstance(data, dict):
            raise ApiError(400, "body must be a JSON object")
        return data

    # -- dispatch ----------------------------------------------------------

    def do_GET(self):
        self._dispatch("GET")

    def do_HEAD(self):
        self._dispatch("GET")

    def do_POST(self):
        self._dispatch("POST")

    def do_PUT(self):
        self._dispatch("PUT")

    def do_DELETE(self):
        self._dispatch("DELETE")

    def _dispatch(self, method):
        try:
            split = urlsplit(self.path)
            path = split.path
            if not path.startswith("/api/") and path != "/api":
                if method != "GET":
                    raise ApiError(404, "not found")
                return self._serve_static(path)
            query = parse_qs(split.query)
            self._route_api(method, path, query)
        except ApiError as exc:
            self._send_json(exc.status, {"error": exc.message})
        except BrokenPipeError:
            pass
        except Exception as exc:  # noqa: BLE001
            self.log_message("unhandled error: %s", exc)
            try:
                self._send_json(500, {"error": "internal server error"})
            except Exception:
                pass

    # -- API routing -------------------------------------------------------

    def _route_api(self, method, path, query):
        parts = [p for p in path.split("/") if p]  # e.g. ['api','devices','1']
        # parts[0] == 'api'
        rest = parts[1:]

        if rest == ["status"] and method == "GET":
            return self._api_status()
        if rest == ["devices"]:
            if method == "GET":
                return self._api_list_devices()
            if method == "POST":
                return self._api_add_device()
            raise ApiError(405, "method not allowed")
        if rest == ["events"] and method == "GET":
            return self._api_events(query)
        if rest == ["sensors"]:
            if method == "GET":
                return self._api_sensors()
            if method == "POST":
                return self._api_add_sensor()
            if method == "PUT":
                return self._api_rename_sensor()
            if method == "DELETE":
                return self._api_remove_sensor()
            raise ApiError(405, "method not allowed")
        if len(rest) == 2 and rest[0] == "devices":
            dev_id = self._parse_id(rest[1])
            if method == "PUT":
                return self._api_update_device(dev_id)
            if method == "DELETE":
                return self._api_delete_device(dev_id)
            raise ApiError(405, "method not allowed")
        if len(rest) == 3 and rest[0] == "devices" and rest[2] == "action":
            dev_id = self._parse_id(rest[1])
            if method == "POST":
                return self._api_action(dev_id)
            raise ApiError(405, "method not allowed")

        raise ApiError(404, "not found")

    @staticmethod
    def _parse_id(raw):
        try:
            return int(raw)
        except (ValueError, TypeError):
            raise ApiError(400, "invalid device id")

    # -- API handlers ------------------------------------------------------

    def _api_status(self):
        app = self.app
        mqtt_status = app.bridge.status() if app.bridge else "unavailable"
        self._send_json(200, {
            "version": VERSION,
            "mock": bool(app.backend.mock),
            "save": app.save_mode,
            "mqtt": mqtt_status,
        })

    def _api_list_devices(self):
        devices = [_with_entity_id(d)
                   for d in self.app.backend.list_devices()]
        self._send_json(200, {"devices": devices})

    def _validate_device_body(self, data, require_name_protocol=True):
        name = data.get("name")
        protocol = data.get("protocol")
        if require_name_protocol:
            if not name or not isinstance(name, str):
                raise ApiError(400, "name is required")
            if not protocol or not isinstance(protocol, str):
                raise ApiError(400, "protocol is required")
        model = data.get("model")
        if model is not None and not isinstance(model, str):
            raise ApiError(400, "model must be a string")
        parameters = data.get("parameters") or {}
        if not isinstance(parameters, dict):
            raise ApiError(400, "parameters must be an object")
        clean_params = {}
        for key in telldus.PARAM_KEYS:
            if key in parameters and parameters[key] is not None:
                clean_params[key] = str(parameters[key])
        return name, protocol, (model or None), clean_params

    def _api_add_device(self):
        data = self._read_body()
        name, protocol, model, params = self._validate_device_body(data)
        with self.app._lock:
            try:
                device = self.app.backend.add_device(
                    name, protocol, model, params)
            except telldus.TelldusError as exc:
                raise ApiError(500, str(exc))
            self.app.persist()
        if self.app.bridge:
            self.app.bridge.device_added(device)
        self._send_json(201, {"device": _with_entity_id(device)})

    def _api_update_device(self, dev_id):
        data = self._read_body()
        name, protocol, model, params = self._validate_device_body(data)
        with self.app._lock:
            old_device = self.app.backend.get_device(dev_id)
            try:
                device = self.app.backend.update_device(
                    dev_id, name, protocol, model, params)
            except KeyError:
                raise ApiError(404, "device not found")
            except telldus.TelldusError as exc:
                raise ApiError(500, str(exc))
            self.app.persist()
        if self.app.bridge:
            self.app.bridge.device_updated(device, old_device)
        self._send_json(200, {"device": _with_entity_id(device)})

    def _api_delete_device(self, dev_id):
        with self.app._lock:
            removed = self.app.backend.get_device(dev_id)
            try:
                self.app.backend.remove_device(dev_id)
            except KeyError:
                raise ApiError(404, "device not found")
            except telldus.TelldusError as exc:
                raise ApiError(500, str(exc))
            self.app.persist()
        if self.app.bridge and removed:
            self.app.bridge.device_removed(removed)
        self.send_response(204)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def _api_action(self, dev_id):
        data = self._read_body()
        action = data.get("action")
        if action not in _VALID_ACTIONS:
            raise ApiError(400, "action must be one of %s"
                           % ", ".join(_VALID_ACTIONS))
        value = data.get("value")
        if action == "dim":
            if value is None:
                raise ApiError(400, "value is required for dim")
            try:
                value = int(value)
            except (ValueError, TypeError):
                raise ApiError(400, "value must be an integer")
            if value < 0 or value > 255:
                raise ApiError(400, "value must be between 0 and 255")
        try:
            self.app.backend.action(dev_id, action, value)
        except KeyError:
            raise ApiError(404, "device not found")
        except ValueError as exc:
            raise ApiError(400, str(exc))
        except telldus.TelldusError as exc:
            raise ApiError(500, str(exc))
        self._send_json(200, {"ok": True})

    def _api_events(self, query):
        since = 0
        if "since" in query:
            try:
                since = int(query["since"][0])
            except (ValueError, TypeError, IndexError):
                since = 0
        events, last = self.app.backend.get_events(since)
        self._send_json(200, {"events": events, "last": last})

    def _api_sensors(self):
        """List seen sensors merged with the added-to-HA registry.

        Every heard sensor appears (with ``added`` reflecting registry state);
        registered sensors not heard since restart appear too, with empty
        ``data``/``ts``.
        """
        registry = self.app.registry
        try:
            seen = self.app.backend.get_sensors()
        except Exception:  # noqa: BLE001
            seen = []
        out = []
        seen_keys = set()
        for s in seen:
            key = registry.key(
                s.get("protocol"), s.get("model"), s.get("sensor_id"))
            seen_keys.add(key)
            entry = registry.get(
                s.get("protocol"), s.get("model"), s.get("sensor_id"))
            out.append(_sensor_view(s, entry))
        for entry in registry.list():
            key = registry.key(
                entry["protocol"], entry.get("model"), entry["sensor_id"])
            if key in seen_keys:
                continue
            stub = {"protocol": entry["protocol"], "model": entry.get("model"),
                    "sensor_id": entry["sensor_id"], "data": {}, "ts": 0}
            out.append(_sensor_view(stub, entry))
        self._send_json(200, {"sensors": out})

    def _validate_sensor_key(self, data):
        protocol = data.get("protocol")
        if not protocol or not isinstance(protocol, str):
            raise ApiError(400, "protocol is required")
        sensor_id = data.get("sensor_id")
        if sensor_id is None:
            raise ApiError(400, "sensor_id is required")
        try:
            sensor_id = int(sensor_id)
        except (ValueError, TypeError):
            raise ApiError(400, "sensor_id must be an integer")
        model = data.get("model")
        if model is not None and not isinstance(model, str):
            raise ApiError(400, "model must be a string")
        return protocol, (model or None), sensor_id

    @staticmethod
    def _validate_sensor_name(data):
        name = data.get("name")
        if not isinstance(name, str) or not name.strip():
            raise ApiError(400, "name is required")
        return name.strip()

    def _sensor_view_for(self, entry):
        seen = self.app.sensor_seen(
            entry["protocol"], entry.get("model"), entry["sensor_id"])
        base = seen or {"protocol": entry["protocol"],
                        "model": entry.get("model"),
                        "sensor_id": entry["sensor_id"], "data": {}, "ts": 0}
        return _sensor_view(base, entry), (seen or {}).get("data") or {}

    def _api_add_sensor(self):
        data = self._read_body()
        protocol, model, sensor_id = self._validate_sensor_key(data)
        name = self._validate_sensor_name(data)
        with self.app._lock:
            if self.app.registry.get(protocol, model, sensor_id) is not None:
                raise ApiError(409, "sensor already added to Home Assistant")
            entry = self.app.registry.add(protocol, model, sensor_id, name)
            self.app.persist()
        view, latest = self._sensor_view_for(entry)
        if self.app.bridge:
            self.app.bridge.sensor_added(entry, latest)
        self._send_json(201, {"sensor": view})

    def _api_rename_sensor(self):
        data = self._read_body()
        protocol, model, sensor_id = self._validate_sensor_key(data)
        name = self._validate_sensor_name(data)
        with self.app._lock:
            entry = self.app.registry.rename(protocol, model, sensor_id, name)
            if entry is None:
                raise ApiError(404, "sensor not added to Home Assistant")
            self.app.persist()
        view, latest = self._sensor_view_for(entry)
        if self.app.bridge:
            self.app.bridge.sensor_updated(entry, latest)
        self._send_json(200, {"sensor": view})

    def _api_remove_sensor(self):
        data = self._read_body()
        protocol, model, sensor_id = self._validate_sensor_key(data)
        with self.app._lock:
            entry = self.app.registry.remove(protocol, model, sensor_id)
            if entry is None:
                raise ApiError(404, "sensor not added to Home Assistant")
            self.app.persist()
        if self.app.bridge:
            self.app.bridge.sensor_removed(entry)
        self.send_response(204)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", "0")
        self.end_headers()

    # -- static ------------------------------------------------------------

    def _serve_static(self, path):
        rel = path.lstrip("/")
        if rel == "" or rel.endswith("/"):
            rel = rel + "index.html"

        # Normalise and prevent directory traversal.
        norm = posixpath.normpath("/" + rel).lstrip("/")
        if norm.startswith("..") or os.path.isabs(norm):
            raise ApiError(404, "not found")
        full = os.path.join(STATIC_DIR, norm)

        if not os.path.isfile(full):
            if norm == "index.html":
                # Static frontend not installed yet: serve a placeholder.
                return self._send_bytes(
                    200, _PLACEHOLDER_HTML, "text/html; charset=utf-8",
                    cache=False)
            raise ApiError(404, "not found")

        ext = os.path.splitext(full)[1].lower()
        content_type = _CONTENT_TYPES.get(ext, "application/octet-stream")
        try:
            with open(full, "rb") as fh:
                body = fh.read()
        except OSError:
            raise ApiError(404, "not found")
        self._send_bytes(200, body, content_type, cache=False)


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, addr, handler, app):
        ThreadingHTTPServer.__init__(self, addr, handler)
        self.app = app


def main():
    force_mock = os.environ.get("TELLDUS_MOCK") == "1"
    backend = telldus.create_backend(force_mock=force_mock)
    try:
        backend.start()
    except Exception as exc:  # noqa: BLE001
        sys.stderr.write("backend start failed (%s); using mock\n" % exc)
        backend = telldus.MockBackend()
        backend.start()

    supervisor = Supervisor()
    registry = SensorRegistry()
    # Load the added-to-HA sensor registry from options. In mock mode / without
    # a supervisor it stays memory-only, mirroring App.save_mode.
    if not backend.mock and supervisor.available:
        options = supervisor.read_options() or {}
        registry.load(options.get("sensors") or [])
    bridge = MqttBridge(backend, supervisor, registry, version=VERSION)
    try:
        bridge.start()
    except Exception as exc:  # noqa: BLE001
        sys.stderr.write("MQTT bridge start failed (%s)\n" % exc)
    app = App(backend, supervisor, registry, bridge)

    server = Server(("0.0.0.0", PORT), Handler, app)
    sys.stderr.write(
        "TellStick web UI listening on 0.0.0.0:%d "
        "(mock=%s, save=%s, mqtt=%s)\n"
        % (PORT, backend.mock, app.save_mode, bridge.status()))
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        bridge.close()
        backend.close()
        server.server_close()


if __name__ == "__main__":
    main()
