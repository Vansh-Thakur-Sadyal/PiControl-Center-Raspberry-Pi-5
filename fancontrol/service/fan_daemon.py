#!/usr/bin/env python3
"""Root-run fan daemon. Discovers fan hwmon instead of hard-coding hwmonN."""
import argparse
import glob
import json
import logging
import os
import time
from pathlib import Path

TEMP_PATHS = [
    "/sys/class/thermal/thermal_zone0/temp",
    "/sys/devices/virtual/thermal/thermal_zone0/temp",
]
LOG = "/var/log/fan-control-v2.log"

logging.basicConfig(
    filename=LOG, level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s"
)

DEFAULT = {
    "mode": "auto", "auto_on": 55, "auto_off": 45, "manual_pwm": 0,
    "winter_time": 450, "summer_time": 900,
    "boost": {"active": False, "kind": None, "started": 0, "duration": 0},
    "fan_curve": [
        {"temp": 40, "pwm": 0}, {"temp": 50, "pwm": 80},
        {"temp": 60, "pwm": 140}, {"temp": 70, "pwm": 200},
        {"temp": 80, "pwm": 255},
    ],
    "overclock_profile": "stock",
}

def read_temp():
    for p in TEMP_PATHS:
        try:
            return int(Path(p).read_text().strip()) / 1000.0
        except (OSError, ValueError):
            continue
    raise RuntimeError("CPU temperature sensor not found")

def discover_fan():
    # Prefer devices with a fan-related name; accept a pwm1 device only when
    # its enable and PWM controls are present.
    candidates = []
    for pwm in glob.glob("/sys/class/hwmon/hwmon*/pwm1"):
        root = os.path.dirname(pwm)
        name = ""
        try:
            name = Path(root, "name").read_text().strip().lower()
        except OSError:
            pass
        enable = os.path.join(root, "pwm1_enable")
        if os.path.exists(enable) and os.access(pwm, os.W_OK) and os.access(enable, os.W_OK):
            score = 0 if ("fan" in name or "pwm" in name) else 1
            candidates.append((score, pwm, enable, os.path.join(root, "fan1_input"), name))
    if not candidates:
        return None
    candidates.sort()
    _, pwm, enable, rpm, name = candidates[0]
    return {"pwm": pwm, "enable": enable, "rpm": rpm, "name": name}

def clamp_pwm(value):
    return max(0, min(255, int(value)))

def set_pwm(fan, value):
    if not fan:
        raise RuntimeError("No writable PWM fan controller discovered")
    value = clamp_pwm(value)
    Path(fan["enable"]).write_text("1")
    Path(fan["pwm"]).write_text(str(value))

def load_state(path):
    try:
        with open(path) as f:
            s = json.load(f)
        merged = dict(DEFAULT)
        merged.update(s)
        merged["boost"] = {**DEFAULT["boost"], **(s.get("boost") or {})}
        return merged
    except Exception as exc:
        logging.error("State read failed: %s", exc)
        return dict(DEFAULT)

def save_state(path, state):
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(state, f, indent=2)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)
    os.chmod(path, 0o666)

def curve_pwm(curve, temp):
    points = sorted(curve, key=lambda p: float(p["temp"]))
    if not points:
        return 255
    if temp <= float(points[0]["temp"]):
        return clamp_pwm(points[0]["pwm"])
    for left, right in zip(points, points[1:]):
        t1, t2 = float(left["temp"]), float(right["temp"])
        if temp <= t2:
            if t2 <= t1:
                return clamp_pwm(right["pwm"])
            ratio = (temp - t1) / (t2 - t1)
            return clamp_pwm(float(left["pwm"]) + ratio * (float(right["pwm"]) - float(left["pwm"])))
    return clamp_pwm(points[-1]["pwm"])

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--state", required=True)
    args = parser.parse_args()
    fan = discover_fan()
    logging.info("Fan controller: %s", fan)
    last_pwm = None
    while True:
        try:
            state = load_state(args.state)
            temp = read_temp()
            now = time.time()
            mode = state.get("mode", "auto")
            boost = state["boost"]
            state_changed = False

            if boost.get("active"):
                elapsed = now - float(boost.get("started", now))
                duration = max(1, int(boost.get("duration", 1)))
                if temp <= 42 or elapsed >= duration:
                    boost["active"] = False
                    boost["kind"] = None
                    state["mode"] = "auto"
                    state_changed = True
                    pwm = curve_pwm(state.get("fan_curve", DEFAULT["fan_curve"]), temp)
                    logging.info("Cooling boost ended")
                else:
                    pwm = 255
            elif mode == "manual":
                pwm = clamp_pwm(state.get("manual_pwm", 0))
            elif mode == "curve":
                pwm = curve_pwm(state.get("fan_curve", DEFAULT["fan_curve"]), temp)
            else:
                # Hysteresis avoids rapid on/off cycling around the threshold.
                if last_pwm is None:
                    last_pwm = 255 if temp >= float(state.get("auto_on", 55)) else 0
                if temp >= float(state.get("auto_on", 55)):
                    pwm = 255
                elif temp <= float(state.get("auto_off", 45)):
                    pwm = 0
                else:
                    pwm = last_pwm

            # Emergency thermal protection overrides manual/automatic requests.
            emergency = float(state.get("emergency_temp", 80))
            if temp >= emergency:
                pwm = 255
                logging.warning("Emergency thermal protection: %.1f C; commanding full fan", temp)
            if fan:
                if pwm != last_pwm:
                    set_pwm(fan, pwm)
            else:
                logging.warning("No supported fan PWM controller found")
            last_pwm = pwm
            if state_changed:
                save_state(args.state, state)
        except Exception:
            logging.exception("Control loop failure")
            # Fail-safe: if a controllable fan was discovered, request full speed.
            try:
                if fan:
                    set_pwm(fan, 255)
            except Exception:
                logging.exception("Could not set fail-safe fan speed")
        time.sleep(2)

if __name__ == "__main__":
    main()
