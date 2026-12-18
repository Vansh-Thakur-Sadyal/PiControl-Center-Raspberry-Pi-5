#!/usr/bin/env python3
import json, os, sys, time, shutil, subprocess
from pathlib import Path
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import (
    QApplication, QWidget, QLabel, QPushButton, QVBoxLayout, QHBoxLayout,
    QSlider, QGroupBox, QTabWidget, QFormLayout, QSpinBox, QComboBox,
    QMessageBox, QProgressBar, QGridLayout
)

ROOT = Path(__file__).resolve().parents[2]
STATE = ROOT / "config" / "state.json"
TEMP = "/sys/class/thermal/thermal_zone0/temp"
DEFAULT = {
    "mode":"auto","auto_on":55,"auto_off":45,"manual_pwm":0,
    "winter_time":450,"summer_time":900,
    "boost":{"active":False,"kind":None,"started":0,"duration":0},
    "fan_curve":[{"temp":40,"pwm":0},{"temp":50,"pwm":80},{"temp":60,"pwm":140},{"temp":70,"pwm":200},{"temp":80,"pwm":255}],
    "overclock_profile":"stock"
}

def read_json():
    try:
        with open(STATE) as f: return json.load(f)
    except Exception: return dict(DEFAULT)

def write_json(s):
    tmp = str(STATE) + ".gui.tmp"
    with open(tmp,"w") as f:
        json.dump(s,f,indent=2)
        f.flush(); os.fsync(f.fileno())
    os.replace(tmp, STATE)

def cpu_temp():
    try: return int(Path(TEMP).read_text())/1000
    except Exception: return None

def fan_rpm():
    import glob
    for p in glob.glob("/sys/class/hwmon/hwmon*/fan1_input"):
        try: return int(Path(p).read_text())
        except Exception: pass
    return None

def cpu_freq():
    try: return int(Path("/sys/devices/system/cpu/cpu0/cpufreq/scaling_cur_freq").read_text())//1000
    except Exception: return None

def fmt(v, suffix=""):
    return f"{v}{suffix}" if v is not None else "Unavailable"

class App(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Fan Control V2 — Raspberry Pi 5")
        self.setMinimumSize(760, 590)
        self.setFont(QFont("Sans Serif", 10))
        self.build()
        self.refresh()
        self.timer = QTimer(self); self.timer.timeout.connect(self.refresh); self.timer.start(1500)

    def build(self):
        root = QVBoxLayout(self)
        title = QLabel("RASPBERRY PI 5  •  FAN CONTROL V2")
        title.setStyleSheet("font-size:20px;font-weight:700;padding:8px;")
        root.addWidget(title)
        self.tabs = QTabWidget(); root.addWidget(self.tabs)

        dash = QWidget(); d = QVBoxLayout(dash)
        grid = QGridLayout()
        self.temp = QLabel("-- °C"); self.rpm = QLabel("-- RPM")
        self.freq = QLabel("-- MHz"); self.mode_label = QLabel("--")
        for i,(name,w) in enumerate([("CPU TEMPERATURE",self.temp),("FAN SPEED",self.rpm),("CPU FREQUENCY",self.freq),("CONTROL MODE",self.mode_label)]):
            box=QGroupBox(name); lay=QVBoxLayout(box); w.setStyleSheet("font-size:23px;font-weight:600;"); lay.addWidget(w); grid.addWidget(box,i//2,i%2)
        d.addLayout(grid)
        self.status = QLabel("Reading system sensors…"); d.addWidget(self.status)
        controls=QGroupBox("Cooling control"); cl=QVBoxLayout(controls)
        row=QHBoxLayout()
        self.auto=QPushButton("Automatic"); self.manual=QPushButton("Manual"); self.curve=QPushButton("Fan curve")
        row.addWidget(self.auto); row.addWidget(self.manual); row.addWidget(self.curve); cl.addLayout(row)
        self.slider=QSlider(Qt.Orientation.Horizontal); self.slider.setRange(0,255)
        self.slider_label=QLabel("Manual output: 0%")
        cl.addWidget(self.slider_label); cl.addWidget(self.slider)
        boost=QHBoxLayout()
        self.winter=QPushButton("Winter boost"); self.summer=QPushButton("Summer boost"); self.stop=QPushButton("Stop boost")
        boost.addWidget(self.winter); boost.addWidget(self.summer); boost.addWidget(self.stop); cl.addLayout(boost)
        d.addWidget(controls); d.addStretch()
        self.tabs.addTab(dash,"Dashboard")

        settings=QWidget(); form=QFormLayout(settings)
        self.on=QSpinBox(); self.on.setRange(40,85); self.off=QSpinBox(); self.off.setRange(30,80)
        self.winter_sec=QSpinBox(); self.winter_sec.setRange(10,7200)
        self.summer_sec=QSpinBox(); self.summer_sec.setRange(10,7200)
        form.addRow("Automatic fan ON temperature (°C)",self.on)
        form.addRow("Automatic fan OFF temperature (°C)",self.off)
        form.addRow("Winter boost duration (seconds)",self.winter_sec)
        form.addRow("Summer boost duration (seconds)",self.summer_sec)
        save=QPushButton("Save cooling settings"); form.addRow(save)
        self.tabs.addTab(settings,"Cooling settings")

        perf=QWidget(); pf=QVBoxLayout(perf)
        pbox=QGroupBox("Raspberry Pi 5 overclocking"); pform=QFormLayout(pbox)
        self.profile=QComboBox(); self.profile.addItem("Stock (default clock)","stock")
        self.profile.addItem("Balanced (2.6 GHz)","balanced")
        self.profile.addItem("Performance (2.8 GHz)","performance")
        pform.addRow("CPU profile",self.profile)
        note=QLabel("Overclocking raises heat and power demand. No voltage increase is applied. A reboot is required. Use only with adequate cooling and a reliable power supply.")
        note.setWordWrap(True); pform.addRow(note)
        apply=QPushButton("Apply profile (administrator permission required)")
        restore=QPushButton("Restore stock boot settings")
        pf.addWidget(pbox); pf.addWidget(apply); pf.addWidget(restore); pf.addStretch()
        self.tabs.addTab(perf,"Performance")

        self.auto.clicked.connect(lambda:self.set_mode("auto"))
        self.manual.clicked.connect(lambda:self.set_mode("manual"))
        self.curve.clicked.connect(lambda:self.set_mode("curve"))
        self.slider.valueChanged.connect(self.slider_changed)
        self.winter.clicked.connect(lambda:self.start_boost("winter"))
        self.summer.clicked.connect(lambda:self.start_boost("summer"))
        self.stop.clicked.connect(self.stop_boost)
        save.clicked.connect(self.save_settings)
        apply.clicked.connect(self.apply_overclock)
        restore.clicked.connect(lambda:self.apply_profile("stock"))

    def refresh(self):
        s=read_json(); t=cpu_temp(); rpm=fan_rpm(); freq=cpu_freq()
        self.temp.setText(fmt(f"{t:.1f}"," °C") if t is not None else "--")
        self.rpm.setText(fmt(rpm," RPM") if rpm is not None else "Not exposed")
        self.freq.setText(fmt(freq," MHz"))
        self.mode_label.setText("BOOST" if s.get("boost",{}).get("active") else s.get("mode","auto").upper())
        self.on.setValue(int(s.get("auto_on",55))); self.off.setValue(int(s.get("auto_off",45)))
        self.winter_sec.setValue(int(s.get("winter_time",450))); self.summer_sec.setValue(int(s.get("summer_time",900)))
        self.profile.setCurrentIndex(max(0,self.profile.findData(s.get("overclock_profile","stock"))))
        mode=s.get("mode","auto")
        self.slider.blockSignals(True); self.slider.setValue(int(s.get("manual_pwm",0))); self.slider.blockSignals(False)
        self.slider.setEnabled(mode=="manual")
        self.slider_label.setText(f"Manual output: {round(self.slider.value()/255*100)}%")
        self.status.setText("Fan controller status is managed by the background service. RPM may be unavailable on some fan/firmware combinations.")

    def set_mode(self,mode):
        s=read_json(); s["mode"]=mode; s["boost"]["active"]=False; write_json(s); self.refresh()

    def slider_changed(self,val):
        self.slider_label.setText(f"Manual output: {round(val/255*100)}%")
        s=read_json()
        if s.get("mode")=="manual":
            s["manual_pwm"]=val; write_json(s)

    def start_boost(self,kind):
        s=read_json(); duration=int(s["winter_time"] if kind=="winter" else s["summer_time"])
        s["boost"]={"active":True,"kind":kind,"started":time.time(),"duration":duration}
        s["mode"]="auto"; write_json(s); self.refresh()

    def stop_boost(self):
        s=read_json(); s["boost"]["active"]=False; s["mode"]="auto"; write_json(s); self.refresh()

    def save_settings(self):
        s=read_json()
        if self.off.value() >= self.on.value():
            QMessageBox.warning(self,"Invalid thresholds","Fan OFF temperature must be lower than fan ON temperature."); return
        s["auto_on"]=self.on.value(); s["auto_off"]=self.off.value()
        s["winter_time"]=self.winter_sec.value(); s["summer_time"]=self.summer_sec.value()
        write_json(s); QMessageBox.information(self,"Saved","Cooling settings saved.")

    def apply_overclock(self):
        profile=self.profile.currentData()
        if profile!="stock":
            answer=QMessageBox.warning(self,"Overclocking warning","This increases heat and power use. Confirm that cooling and power are adequate. Apply this profile?",QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No)
            if answer!=QMessageBox.StandardButton.Yes: return
        self.apply_profile(profile)

    def apply_profile(self,profile):
        helper=ROOT/"fancontrol/service/overclock_helper.py"
        try:
            result=subprocess.run(["pkexec","/usr/bin/python3",str(helper),profile],capture_output=True,text=True,timeout=90)
            if result.returncode==0:
                s=read_json(); s["overclock_profile"]=profile; write_json(s)
                QMessageBox.information(self,"Boot configuration updated",result.stdout.strip()+"\n\nReboot the Pi to activate it.")
            else:
                QMessageBox.warning(self,"Could not apply profile",result.stderr.strip() or result.stdout.strip() or "Administrator action cancelled or failed.")
        except Exception as e: QMessageBox.critical(self,"Error",str(e))

if __name__=="__main__":
    app=QApplication(sys.argv); w=App(); w.show(); sys.exit(app.exec())
