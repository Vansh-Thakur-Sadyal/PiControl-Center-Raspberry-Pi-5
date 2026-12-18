# Changelog

## 3.1.0
- Added persistent 24-hour sensor history and selectable 1h/12h/24h graphs.
- Added per-core CPU load, GPU frequency and GPU memory readings where exposed.
- Added fan health status using available RPM feedback.
- Added emergency full-fan override at a configurable temperature threshold.
- Added optional 15-second stress-ng CPU benchmark.
- Added dark/light/system theme choices.

## V3.2
- Persist cooling thresholds, boost durations, and appearance selection in the state file.
- Detect Raspberry Pi GPU/V3D clock through `vcgencmd measure_clock` when available; display MHz consistently.
- Capture benchmark output from both stdout and stderr and show a results dialog after completion.
- Installer uses elevated permission change for the root-run daemon's shared state file.

## V3.3
- Cooling controls load the saved values when the GUI opens.
- Spin boxes commit edits after typing instead of tracking partially typed values.
- Fan daemon no longer rewrites the shared state file every two seconds; it writes only when a boost expires, preventing settings-save races.
- Correct elapsed uptime formatting using total elapsed seconds (days/hours/minutes).
- GPU clock detection handles Raspberry Pi 5 V3D clock output and treats 0 MHz as a valid idle state rather than N/A.

## V3.4
- Fixed cooling fields reverting while typing: the 2-second dashboard refresh no longer resets editable controls.
- Save confirmation now echoes the values read back from the state file.
- Added a GPU benchmark action using glmark2, with captured output and score display.
- Installer installs glmark2 for the optional graphical GPU benchmark.
- Fixed the V3D clock output regular expression used to parse `vcgencmd measure_clock`.

## V3.5
- History graph range now saves and restores across application restarts.
- Cooling page clarifies that edits are committed with its Save button.
- Dashboard fan mode, manual PWM, boost state, appearance, and cooling settings continue to use the shared persistent state.

## V3.5.1
- Fixed GPU clock parser group index that caused the GUI to crash during startup.

## V3.6
- CPU benchmark duration is user-selectable (5–3600 seconds); removed fixed 15-second run.
- GPU benchmark duration is user-selectable (5–3600 seconds) and runs glmark2 in continuous mode for the selected time.
- Samples V3D clock every 500 ms during GPU benchmarking and reports peak observed clock in results.
- Persists CPU and GPU benchmark duration choices.
- V3.6.1: stops GPU benchmark timer cleanly and routes live GPU output to the GPU status line.

## V3.6.2
- GPU benchmark now runs complete finite glmark2 passes until the selected duration has elapsed (at least one full pass).
- This avoids terminating glmark2 --run-forever before its final score is printed.
- Corrected score-line parsing and always presents the full captured output, including renderer errors if no score is produced.

## V3.7 CPU Edition
- Removed GPU frequency and GPU memory cards from the dashboard and diagnostics.
- Removed GPU benchmark controls, status, clock sampling, and GPU benchmark result dialogs.
- Removed GPU-only state settings and glmark2 installer dependency.
- Retained CPU benchmarking, fan control, thermal monitoring, cooling settings, history graphs, and diagnostics.

## V3.7.1 CPU Edition
- Restored the Raspberry Pi throttling/undervoltage diagnostic helper removed during GPU feature cleanup.
