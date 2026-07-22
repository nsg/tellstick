"""TellStick backend: libtelldus-core ctypes wrapper, event/sensor stores and a
MockBackend with an identical interface.

Python 3.9 compatible, stdlib only.
"""

import ctypes
import threading
import time
from collections import deque

# ---------------------------------------------------------------------------
# Constants (from telldus-core telldus/telldus.h)
# ---------------------------------------------------------------------------

TELLSTICK_TURNON = 1
TELLSTICK_TURNOFF = 2
TELLSTICK_DIM = 16
TELLSTICK_LEARN = 32

TELLSTICK_SUCCESS = 0

# Parameter names we understand / persist.
PARAM_KEYS = ("house", "unit", "code", "fade", "system", "units")

# Keys used to detect "identical" consecutive command events for coalescing.
_DEDUP_KEYS = ("protocol", "model", "house", "unit", "code", "method")

_MAX_EVENTS = 200


# ---------------------------------------------------------------------------
# Shared stores
# ---------------------------------------------------------------------------

class EventStore(object):
    """Ring buffer of raw RF command events with coalescing of consecutive
    identical events. Thread-safe (callbacks fire on a library thread)."""

    def __init__(self, maxlen=_MAX_EVENTS):
        self._lock = threading.Lock()
        self._events = deque(maxlen=maxlen)
        self._seq = 0

    def add(self, parsed, raw):
        """parsed: dict of key->value from the raw command event."""
        with self._lock:
            if self._events:
                last = self._events[-1]
                if all(last.get(k) == parsed.get(k) for k in _DEDUP_KEYS):
                    # Coalesce: bump count, refresh ts, advance seq so pollers
                    # notice the change.
                    self._seq += 1
                    last["count"] += 1
                    last["ts"] = time.time()
                    last["seq"] = self._seq
                    last["raw"] = raw
                    return
            self._seq += 1
            entry = {
                "seq": self._seq,
                "ts": time.time(),
                "class": parsed.get("class", "command"),
                "count": 1,
                "raw": raw,
            }
            for k in ("protocol", "model", "house", "unit", "code", "method",
                      "group", "level"):
                if parsed.get(k) is not None:
                    entry[k] = parsed[k]
            self._events.append(entry)

    def get(self, since=0):
        with self._lock:
            events = [dict(e) for e in self._events if e["seq"] > since]
            last = self._seq
        return events, last


class SensorStore(object):
    """Latest reading per (protocol, model, sensor_id)."""

    _DATATYPE_TEMP = 1
    _DATATYPE_HUMIDITY = 2

    def __init__(self):
        self._lock = threading.Lock()
        self._sensors = {}
        self._listeners = []

    def add_listener(self, cb):
        """Register cb(protocol, model, sensor_id, data) fired after updates."""
        self._listeners.append(cb)

    def update(self, protocol, model, sensor_id, data_type, value):
        key = (protocol, model, sensor_id)
        with self._lock:
            entry = self._sensors.get(key)
            if entry is None:
                entry = {
                    "protocol": protocol,
                    "model": model,
                    "sensor_id": sensor_id,
                    "data": {},
                    "ts": 0.0,
                }
                self._sensors[key] = entry
            if data_type == self._DATATYPE_TEMP:
                entry["data"]["temperature"] = value
            elif data_type == self._DATATYPE_HUMIDITY:
                entry["data"]["humidity"] = value
            entry["ts"] = time.time()
            snapshot = dict(entry["data"])
        for cb in list(self._listeners):
            try:
                cb(protocol, model, sensor_id, snapshot)
            except Exception:
                pass

    def get(self):
        with self._lock:
            return [dict(e, data=dict(e["data"])) for e in self._sensors.values()]


# ---------------------------------------------------------------------------
# Raw event parsing
# ---------------------------------------------------------------------------

def parse_raw_event(data):
    """Parse a semicolon-terminated key:value string into a dict."""
    parsed = {}
    for part in data.split(";"):
        part = part.strip()
        if not part or ":" not in part:
            continue
        key, _, value = part.partition(":")
        parsed[key.strip()] = value.strip()
    return parsed


# ---------------------------------------------------------------------------
# Errors
# ---------------------------------------------------------------------------

class TelldusError(Exception):
    pass


# ---------------------------------------------------------------------------
# ctypes callback prototypes
# ---------------------------------------------------------------------------

_RAW_CB = ctypes.CFUNCTYPE(
    None, ctypes.c_char_p, ctypes.c_int, ctypes.c_int, ctypes.c_void_p)
_SENSOR_CB = ctypes.CFUNCTYPE(
    None, ctypes.c_char_p, ctypes.c_char_p, ctypes.c_int, ctypes.c_int,
    ctypes.c_char_p, ctypes.c_int, ctypes.c_int, ctypes.c_void_p)
# void (*TDDeviceEvent)(int deviceId, int method, const char *data,
#                       int callbackId, void *context)
_DEVICE_CB = ctypes.CFUNCTYPE(
    None, ctypes.c_int, ctypes.c_int, ctypes.c_char_p, ctypes.c_int,
    ctypes.c_void_p)


def _method_to_state(method, data):
    """Map a TELLSTICK_* method bitflag + data string to (lastcmd, dimvalue).

    Returns None when the method is not a state-changing on/off/dim command.
    """
    if method & TELLSTICK_DIM:
        dimvalue = None
        if data:
            try:
                dimvalue = int(data)
            except (ValueError, TypeError):
                dimvalue = None
        return "dim", dimvalue
    if method & TELLSTICK_TURNOFF:
        return "off", None
    if method & TELLSTICK_TURNON:
        return "on", None
    return None


class TelldusBackend(object):
    """Real backend backed by libtelldus-core via ctypes."""

    def __init__(self):
        self.mock = False
        self.events = EventStore()
        self.sensors = SensorStore()
        self._device_listeners = []
        self._lib = self._load()
        self._configure()
        # Keep callback objects referenced for the process lifetime.
        self._raw_cb = _RAW_CB(self._on_raw_event)
        self._sensor_cb = _SENSOR_CB(self._on_sensor_event)
        self._device_cb = _DEVICE_CB(self._on_device_event)
        self._raw_cb_id = None
        self._sensor_cb_id = None
        self._device_cb_id = None

    # -- device-state listeners --------------------------------------------

    def add_device_listener(self, cb):
        """Register cb(device_id, lastcmd, dimvalue) for device state changes."""
        self._device_listeners.append(cb)

    def _fire_device_event(self, device_id, lastcmd, dimvalue):
        for cb in list(self._device_listeners):
            try:
                cb(device_id, lastcmd, dimvalue)
            except Exception:
                pass

    # -- library loading ---------------------------------------------------

    @staticmethod
    def _load():
        last_err = None
        for name in ("libtelldus-core.so.2", "libtelldus-core.so"):
            try:
                return ctypes.CDLL(name)
            except OSError as exc:
                last_err = exc
        raise TelldusError("cannot load libtelldus-core: %s" % last_err)

    def _configure(self):
        lib = self._lib
        c_int = ctypes.c_int
        c_void_p = ctypes.c_void_p
        c_char_p = ctypes.c_char_p
        c_ubyte = ctypes.c_ubyte
        c_bool = ctypes.c_bool

        lib.tdInit.restype = None
        lib.tdClose.restype = None
        lib.tdReleaseString.argtypes = [c_void_p]
        lib.tdReleaseString.restype = None

        lib.tdTurnOn.argtypes = [c_int]
        lib.tdTurnOn.restype = c_int
        lib.tdTurnOff.argtypes = [c_int]
        lib.tdTurnOff.restype = c_int
        lib.tdDim.argtypes = [c_int, c_ubyte]
        lib.tdDim.restype = c_int
        lib.tdLearn.argtypes = [c_int]
        lib.tdLearn.restype = c_int

        lib.tdGetNumberOfDevices.restype = c_int
        lib.tdGetDeviceId.argtypes = [c_int]
        lib.tdGetDeviceId.restype = c_int

        for name in ("tdGetName", "tdGetProtocol", "tdGetModel"):
            fn = getattr(lib, name)
            fn.argtypes = [c_int]
            fn.restype = c_void_p

        lib.tdGetDeviceParameter.argtypes = [c_int, c_char_p, c_char_p]
        lib.tdGetDeviceParameter.restype = c_void_p

        lib.tdSetName.argtypes = [c_int, c_char_p]
        lib.tdSetName.restype = c_bool
        lib.tdSetProtocol.argtypes = [c_int, c_char_p]
        lib.tdSetProtocol.restype = c_bool
        lib.tdSetModel.argtypes = [c_int, c_char_p]
        lib.tdSetModel.restype = c_bool
        lib.tdSetDeviceParameter.argtypes = [c_int, c_char_p, c_char_p]
        lib.tdSetDeviceParameter.restype = c_bool

        lib.tdAddDevice.restype = c_int
        lib.tdRemoveDevice.argtypes = [c_int]
        lib.tdRemoveDevice.restype = c_bool

        lib.tdMethods.argtypes = [c_int, c_int]
        lib.tdMethods.restype = c_int

        lib.tdRegisterRawDeviceEvent.argtypes = [_RAW_CB, c_void_p]
        lib.tdRegisterRawDeviceEvent.restype = c_int
        lib.tdRegisterSensorEvent.argtypes = [_SENSOR_CB, c_void_p]
        lib.tdRegisterSensorEvent.restype = c_int
        lib.tdRegisterDeviceEvent.argtypes = [_DEVICE_CB, c_void_p]
        lib.tdRegisterDeviceEvent.restype = c_int
        lib.tdUnregisterCallback.argtypes = [c_int]
        lib.tdUnregisterCallback.restype = c_int

        lib.tdLastSentCommand.argtypes = [c_int, c_int]
        lib.tdLastSentCommand.restype = c_int
        lib.tdLastSentValue.argtypes = [c_int]
        lib.tdLastSentValue.restype = c_void_p

        lib.tdGetErrorString.argtypes = [c_int]
        lib.tdGetErrorString.restype = c_void_p

    # -- lifecycle ---------------------------------------------------------

    def start(self):
        self._lib.tdInit()
        self._raw_cb_id = self._lib.tdRegisterRawDeviceEvent(self._raw_cb, None)
        self._sensor_cb_id = self._lib.tdRegisterSensorEvent(
            self._sensor_cb, None)
        self._device_cb_id = self._lib.tdRegisterDeviceEvent(
            self._device_cb, None)

    def close(self):
        try:
            if self._raw_cb_id is not None:
                self._lib.tdUnregisterCallback(self._raw_cb_id)
            if self._sensor_cb_id is not None:
                self._lib.tdUnregisterCallback(self._sensor_cb_id)
            if self._device_cb_id is not None:
                self._lib.tdUnregisterCallback(self._device_cb_id)
            self._lib.tdClose()
        except Exception:
            pass

    # -- helpers -----------------------------------------------------------

    def _get_str(self, fn, *args):
        ptr = fn(*args)
        if not ptr:
            return None
        try:
            val = ctypes.cast(ptr, ctypes.c_char_p).value
        finally:
            self._lib.tdReleaseString(ptr)
        if val is None:
            return None
        return val.decode("utf-8", "replace")

    def _error_string(self, code):
        try:
            msg = self._get_str(self._lib.tdGetErrorString, code)
        except Exception:
            msg = None
        return msg or ("error %d" % code)

    # -- callbacks ---------------------------------------------------------

    def _on_raw_event(self, data, controller_id, callback_id, context):
        try:
            raw = data.decode("utf-8", "replace") if data else ""
            parsed = parse_raw_event(raw)
            if parsed.get("class") == "sensor":
                return
            self.events.add(parsed, raw)
        except Exception:
            pass

    def _on_sensor_event(self, protocol, model, sensor_id, data_type, value,
                         timestamp, callback_id, context):
        try:
            proto = protocol.decode("utf-8", "replace") if protocol else ""
            mod = model.decode("utf-8", "replace") if model else ""
            val = value.decode("utf-8", "replace") if value else ""
            self.sensors.update(proto, mod, sensor_id, data_type, val)
        except Exception:
            pass

    def _on_device_event(self, device_id, method, data, callback_id, context):
        try:
            text = data.decode("utf-8", "replace") if data else ""
            mapped = _method_to_state(method, text)
            if mapped is None:
                return
            lastcmd, dimvalue = mapped
            self._fire_device_event(device_id, lastcmd, dimvalue)
        except Exception:
            pass

    # -- device queries ----------------------------------------------------

    def _device_dict(self, dev_id):
        name = self._get_str(self._lib.tdGetName, dev_id) or ""
        protocol = self._get_str(self._lib.tdGetProtocol, dev_id) or ""
        model = self._get_str(self._lib.tdGetModel, dev_id) or None

        parameters = {}
        for key in PARAM_KEYS:
            value = self._get_str(
                self._lib.tdGetDeviceParameter, dev_id, key.encode("utf-8"),
                b"")
            if value:
                parameters[key] = value

        supported = self._lib.tdMethods(
            dev_id,
            TELLSTICK_TURNON | TELLSTICK_TURNOFF | TELLSTICK_DIM
            | TELLSTICK_LEARN)
        methods = {
            "on": bool(supported & TELLSTICK_TURNON),
            "off": bool(supported & TELLSTICK_TURNOFF),
            "dim": bool(supported & TELLSTICK_DIM),
            "learn": bool(supported & TELLSTICK_LEARN),
        }

        last = self._lib.tdLastSentCommand(
            dev_id, TELLSTICK_TURNON | TELLSTICK_TURNOFF | TELLSTICK_DIM)
        if last == TELLSTICK_TURNON:
            lastcmd = "on"
        elif last == TELLSTICK_TURNOFF:
            lastcmd = "off"
        elif last == TELLSTICK_DIM:
            lastcmd = "dim"
        else:
            lastcmd = None

        dimvalue = None
        val = self._get_str(self._lib.tdLastSentValue, dev_id)
        if val:
            try:
                dimvalue = int(val)
            except (ValueError, TypeError):
                dimvalue = None

        return {
            "id": dev_id,
            "name": name,
            "protocol": protocol,
            "model": model,
            "parameters": parameters,
            "methods": methods,
            "state": {"lastcmd": lastcmd, "dimvalue": dimvalue},
        }

    def list_devices(self):
        count = self._lib.tdGetNumberOfDevices()
        devices = []
        for index in range(count):
            dev_id = self._lib.tdGetDeviceId(index)
            devices.append(self._device_dict(dev_id))
        return devices

    def get_device(self, dev_id):
        count = self._lib.tdGetNumberOfDevices()
        for index in range(count):
            if self._lib.tdGetDeviceId(index) == dev_id:
                return self._device_dict(dev_id)
        return None

    def controllers(self):
        # Number of configured devices is a reasonable proxy; controllers count
        # is not exposed by the simple API used here.
        return self._lib.tdGetNumberOfDevices()

    # -- mutations ---------------------------------------------------------

    def _apply_device(self, dev_id, name, protocol, model, parameters):
        if name is not None:
            self._lib.tdSetName(dev_id, name.encode("utf-8"))
        if protocol is not None:
            self._lib.tdSetProtocol(dev_id, protocol.encode("utf-8"))
        if model:
            self._lib.tdSetModel(dev_id, model.encode("utf-8"))
        for key in PARAM_KEYS:
            if parameters and parameters.get(key) is not None:
                self._lib.tdSetDeviceParameter(
                    dev_id, key.encode("utf-8"),
                    str(parameters[key]).encode("utf-8"))

    def add_device(self, name, protocol, model=None, parameters=None):
        dev_id = self._lib.tdAddDevice()
        if dev_id < 0:
            raise TelldusError(self._error_string(dev_id))
        self._apply_device(dev_id, name, protocol, model, parameters)
        return self._device_dict(dev_id)

    def update_device(self, dev_id, name, protocol, model=None,
                      parameters=None):
        if self.get_device(dev_id) is None:
            raise KeyError(dev_id)
        self._apply_device(dev_id, name, protocol, model, parameters)
        return self._device_dict(dev_id)

    def remove_device(self, dev_id):
        if self.get_device(dev_id) is None:
            raise KeyError(dev_id)
        if not self._lib.tdRemoveDevice(dev_id):
            raise TelldusError("failed to remove device %d" % dev_id)

    def action(self, dev_id, action, value=None):
        if self.get_device(dev_id) is None:
            raise KeyError(dev_id)
        if action == "on":
            res = self._lib.tdTurnOn(dev_id)
        elif action == "off":
            res = self._lib.tdTurnOff(dev_id)
        elif action == "dim":
            level = 0 if value is None else int(value)
            level = max(0, min(255, level))
            res = self._lib.tdDim(dev_id, level)
        elif action == "learn":
            res = self._lib.tdLearn(dev_id)
        else:
            raise ValueError("unknown action: %s" % action)
        if res != TELLSTICK_SUCCESS:
            raise TelldusError(self._error_string(res))

    # -- feeds -------------------------------------------------------------

    def get_events(self, since=0):
        return self.events.get(since)

    def get_sensors(self):
        return self.sensors.get()


# ---------------------------------------------------------------------------
# Mock backend
# ---------------------------------------------------------------------------

class MockBackend(object):
    """In-memory backend with the same interface as TelldusBackend."""

    def __init__(self):
        self.mock = True
        self.events = EventStore()
        self.sensors = SensorStore()
        self._device_listeners = []
        self._lock = threading.Lock()
        self._next_id = 1
        self._devices = {}
        self._stop = threading.Event()
        self._thread = None

        self._add_mock(
            "Living room lamp", "arctech", "selflearning-switch",
            {"house": "12345678", "unit": "1"})
        self._add_mock(
            "Bedroom dimmer", "arctech", "selflearning-dimmer",
            {"house": "12345678", "unit": "2"})

    # -- device-state listeners --------------------------------------------

    def add_device_listener(self, cb):
        """Register cb(device_id, lastcmd, dimvalue) for device state changes."""
        self._device_listeners.append(cb)

    def _fire_device_event(self, device_id, lastcmd, dimvalue):
        for cb in list(self._device_listeners):
            try:
                cb(device_id, lastcmd, dimvalue)
            except Exception:
                pass

    # -- helpers -----------------------------------------------------------

    def _add_mock(self, name, protocol, model, parameters):
        dev_id = self._next_id
        self._next_id += 1
        self._devices[dev_id] = {
            "id": dev_id,
            "name": name,
            "protocol": protocol,
            "model": model,
            "parameters": dict(parameters or {}),
            "lastcmd": None,
            "dimvalue": None,
        }
        return dev_id

    @staticmethod
    def _methods_for(model):
        model = model or ""
        dim = "dimmer" in model or model in ("selflearning", "ikea")
        learn = "selflearning" in model or model in ("selflearning", "ikea",
                                                      "ecosavers")
        return {"on": True, "off": True, "dim": dim, "learn": learn}

    def _public(self, dev):
        return {
            "id": dev["id"],
            "name": dev["name"],
            "protocol": dev["protocol"],
            "model": dev["model"],
            "parameters": dict(dev["parameters"]),
            "methods": self._methods_for(dev["model"]),
            "state": {"lastcmd": dev["lastcmd"], "dimvalue": dev["dimvalue"]},
        }

    # -- lifecycle ---------------------------------------------------------

    def start(self):
        self._thread = threading.Thread(target=self._emit_loop, daemon=True)
        self._thread.start()

    def close(self):
        self._stop.set()

    def _emit_loop(self):
        combos = [
            {"class": "command", "protocol": "arctech", "model": "selflearning",
             "house": "12345678", "unit": "1", "group": "0", "method": "turnon"},
            {"class": "command", "protocol": "arctech", "model": "selflearning",
             "house": "12345678", "unit": "2", "group": "0",
             "method": "turnoff"},
            {"class": "command", "protocol": "sartano", "model": "codeswitch",
             "code": "1011000010", "method": "turnon"},
        ]
        i = 0
        last_sensor = 0.0
        last_remote = 0.0
        remote_on = False
        while not self._stop.is_set():
            combo = combos[i % len(combos)]
            raw = ";".join("%s:%s" % (k, v) for k, v in combo.items()) + ";"
            self.events.add(combo, raw)
            i += 1

            now = time.time()
            if now - last_sensor >= 10:
                last_sensor = now
                temp = "%.1f" % (18.0 + (i % 10) * 0.5)
                hum = "%d" % (40 + (i % 20))
                self.sensors.update(
                    "fineoffset", "temperaturehumidity", 135, 1, temp)
                self.sensors.update(
                    "fineoffset", "temperaturehumidity", 135, 2, hum)

            # Simulate an external remote toggling device 1 every ~15s so
            # state publishing (device events) is testable without hardware.
            if now - last_remote >= 15:
                last_remote = now
                remote_on = not remote_on
                with self._lock:
                    dev = self._devices.get(1)
                    if dev is not None:
                        dev["lastcmd"] = "on" if remote_on else "off"
                if dev is not None:
                    self._fire_device_event(
                        1, "on" if remote_on else "off", None)

            self._stop.wait(5)

    # -- device API --------------------------------------------------------

    def list_devices(self):
        with self._lock:
            return [self._public(d) for d in self._devices.values()]

    def get_device(self, dev_id):
        with self._lock:
            dev = self._devices.get(dev_id)
            return self._public(dev) if dev else None

    def controllers(self):
        return 1

    def add_device(self, name, protocol, model=None, parameters=None):
        with self._lock:
            dev_id = self._add_mock(name, protocol, model, parameters)
            return self._public(self._devices[dev_id])

    def update_device(self, dev_id, name, protocol, model=None,
                      parameters=None):
        with self._lock:
            dev = self._devices.get(dev_id)
            if dev is None:
                raise KeyError(dev_id)
            if name is not None:
                dev["name"] = name
            if protocol is not None:
                dev["protocol"] = protocol
            dev["model"] = model
            dev["parameters"] = dict(parameters or {})
            return self._public(dev)

    def remove_device(self, dev_id):
        with self._lock:
            if dev_id not in self._devices:
                raise KeyError(dev_id)
            del self._devices[dev_id]

    def action(self, dev_id, action, value=None):
        fire = None
        with self._lock:
            dev = self._devices.get(dev_id)
            if dev is None:
                raise KeyError(dev_id)
            if action == "on":
                dev["lastcmd"] = "on"
                fire = ("on", None)
            elif action == "off":
                dev["lastcmd"] = "off"
                fire = ("off", None)
            elif action == "dim":
                dev["lastcmd"] = "dim"
                dev["dimvalue"] = 0 if value is None else int(value)
                fire = ("dim", dev["dimvalue"])
            elif action == "learn":
                pass
            else:
                raise ValueError("unknown action: %s" % action)
        # Fire outside the lock: a real TellStick reports the resulting state
        # back through a device-event callback, so mirror that here.
        if fire is not None:
            self._fire_device_event(dev_id, fire[0], fire[1])

    def get_events(self, since=0):
        return self.events.get(since)

    def get_sensors(self):
        return self.sensors.get()


# ---------------------------------------------------------------------------
# Factory
# ---------------------------------------------------------------------------

def create_backend(force_mock=False):
    """Return (backend, mock_bool). Falls back to MockBackend on load error."""
    if force_mock:
        return MockBackend()
    try:
        backend = TelldusBackend()
        return backend
    except Exception:
        return MockBackend()
