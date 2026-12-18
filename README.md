# PiControl Center - Raspberry Pi 5

**A desktop system monitor and fan-control utility for Raspberry Pi 5.**

PiControl Center provides a live view of Raspberry Pi system health and cooling controls in a PyQt6 desktop application. The V3.7.1 CPU Edition focuses on CPU, memory, storage, and thermal monitoring; GPU monitoring and GPU benchmarking are intentionally excluded.

## Features

### System monitoring

- Live CPU temperature and overall CPU utilization.
- Per-core CPU utilization.
- RAM usage and available memory.
- Storage usage.
- CPU frequency.
- Network information and system uptime.
- Historical CPU-load and temperature graphs, with 1-hour, 12-hour, and 24-hour ranges.
- Fan health information when the system exposes fan RPM feedback.

### Fan control

- Automatic fan control using a configurable temperature curve.
- Manual fan mode with adjustable fan output.
- Editable automatic fan-on and fan-off temperature thresholds.
- Winter and Summer timed cooling boosts, with configurable durations.
- Configurable emergency temperature threshold that requests full fan output.
- Persistent cooling settings shared with the background fan service.

Fan-control availability depends on the fan, kernel, firmware, and writable PWM interface exposed by the system. The emergency setting is a software safeguard, not a replacement for appropriate cooling hardware or supervision.

### Performance and diagnostics

- CPU benchmark using `stress-ng`, with a configurable duration.
- Firmware throttling and undervoltage diagnostics when `vcgencmd` is available.
- System information and fan diagnostics.
- Exportable system report.

Benchmarking increases CPU load and heat. Confirm that the cooling system is working before running a benchmark.

### Interface

- Dashboard-style graphical interface.
- System, Dark, and Light appearance modes.
- Cooling controls, diagnostics, and performance graphs.
- CPU-focused design; no GPU monitoring or GPU benchmark controls.

## Compatibility

| Component | Target |
| --- | --- |
| Device | Raspberry Pi 5 |
| Operating system | Raspberry Pi OS 64-bit (Debian-based; Trixie target) |
| Architecture | ARM64 |
| Python | Python 3 |
| GUI framework | PyQt6 |

The installer uses `apt-get` and is intended for Raspberry Pi OS or a compatible Debian-based system. Some readings depend on the Raspberry Pi firmware and hardware interfaces being available.

## Installation

Clone the repository and run the installer:

```bash
git clone https://github.com/Vansh-Thakur-Sadyal/PiControl-Center-Raspberry-Pi-5.git
cd PiControl-Center-Raspberry-Pi-5
chmod +x install.sh
./install.sh
```

The installer:

1. Installs Python 3, PyQt6, `psutil`, and `stress-ng` through `apt`.
2. Copies the application to `~/Projects/Fan_Control`.
3. Creates `config/state.json` from `config/state.example.json` if needed.
4. Installs and enables the `fan-control-v2.service` system service.
5. Adds a desktop application launcher.

The installer requests administrator privileges for package installation and service setup.

## Launching the application

After installation, launch the graphical interface with:

```bash
python3 ~/Projects/Fan_Control/fancontrol/gui/picontrol_gui.py
```

The installed desktop launcher can also be used from the system application menu.

## Service management

The fan controller runs as a system service:

```bash
sudo systemctl status fan-control-v2.service
sudo systemctl start fan-control-v2.service
sudo systemctl stop fan-control-v2.service
sudo systemctl restart fan-control-v2.service
sudo systemctl enable fan-control-v2.service
```

The installer enables and starts the service. Its state file is located at `~/Projects/Fan_Control/config/state.json`.

## Uninstallation

Run the included uninstaller:

```bash
chmod +x uninstall.sh
./uninstall.sh
```

It removes the service and launcher, then asks whether to delete the installed project directory and its settings.

## Project structure

```text
PiControl-Center-Raspberry-Pi-5/
├── config/
│   ├── README.txt
│   └── state.example.json
├── fancontrol/
│   ├── gui/
│   │   ├── fan_control_gui.py
│   │   └── picontrol_gui.py
│   └── service/
│       ├── fan_daemon.py
│       └── overclock_helper.py
├── install.sh
├── uninstall.sh
├── CHANGELOG.md
├── LICENSE
└── README.md
```

The primary desktop entry point is `fancontrol/gui/picontrol_gui.py`. The installer creates the runtime `config/state.json` file; the example configuration is provided in the repository.

## Important notes

- Designed primarily for Raspberry Pi 5 running a compatible 64-bit Debian-based OS.
- Fan operation requires compatible hardware and a supported fan-control interface.
- Temperature, frequency, throttling, and RPM readings may be unavailable if firmware or kernel interfaces are missing.
- Avoid changing fan thresholds without understanding your cooling hardware.
- Keep adequate cooling in place when running CPU benchmarks or other sustained workloads.
- GPU monitoring and GPU benchmarking are intentionally not part of this CPU Edition.

## Version

- **Version:** V3.7.1
- **Edition:** CPU Only
- **Platform:** Raspberry Pi 5
- **Release type:** Fixed release

See [CHANGELOG.md](CHANGELOG.md) for release notes.

## Contributing

Bug reports, suggestions, and contributions are welcome. Please open an issue to describe a problem or proposed change, or submit a pull request.

## License

This project is distributed under the MIT License. See [LICENSE](LICENSE) for details.

---

Developed for Raspberry Pi 5 enthusiasts.
