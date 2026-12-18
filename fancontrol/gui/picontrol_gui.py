#!/usr/bin/env python3
import sys, shlex, os, json, time, platform, subprocess, shutil, glob, re
from pathlib import Path
from collections import deque
import psutil
from PyQt6.QtCore import Qt, QTimer, QProcess
from PyQt6.QtGui import QPainter, QPen
from PyQt6.QtWidgets import (QApplication, QMainWindow, QWidget, QLabel, QPushButton,
    QVBoxLayout, QHBoxLayout, QGridLayout, QGroupBox, QSlider, QTabWidget,
    QSpinBox, QFormLayout, QMessageBox, QTextEdit, QFileDialog, QComboBox,
    QProgressBar)

ROOT=Path(__file__).resolve().parents[2]
STATE=ROOT/"config/state.json"
HISTORY=ROOT/"config/metrics_history.jsonl"
DEFAULT={"mode":"auto","manual_pwm":0,"auto_on":55,"auto_off":45,
         "winter_time":300,"summer_time":600,"emergency_temp":80,"appearance":"System theme","history_range":"1 hour","cpu_bench_seconds":60,
         "boost":{"active":False,"kind":None,"started":0,"duration":0}}

def read_state():
    try:
        s=json.loads(STATE.read_text())
        s["boost"]={**DEFAULT["boost"],**(s.get("boost") or {})}
        return {**DEFAULT,**s}
    except Exception:
        return dict(DEFAULT)

def write_state(s):
    tmp=str(STATE)+".tmp"
    with open(tmp,"w") as f:
        json.dump(s,f,indent=2); f.flush(); os.fsync(f.fileno())
    os.replace(tmp,STATE)

def temp_c():
    for p in ("/sys/class/thermal/thermal_zone0/temp","/sys/devices/virtual/thermal/thermal_zone0/temp"):
        try: return int(Path(p).read_text())/1000
        except Exception: pass
    return None

def read_first(paths, scale=1):
    for p in paths:
        try: return int(Path(p).read_text().strip())/scale
        except Exception: pass
    return None

def cpu_freq():
    try: return psutil.cpu_freq().current
    except Exception: return None


def throttling():
    """Return Raspberry Pi firmware throttling and undervoltage flags."""
    cmd = shutil.which("vcgencmd")
    if not cmd:
        return "unavailable (vcgencmd not found)"
    try:
        result = subprocess.run(
            [cmd, "get_throttled"],
            capture_output=True, text=True, timeout=3, check=False
        )
        output = (result.stdout or result.stderr).strip()
        return output if output else f"unavailable (exit {result.returncode})"
    except (OSError, subprocess.SubprocessError) as exc:
        return f"unavailable ({exc})"


def fan_data():
    for p in glob.glob("/sys/class/hwmon/hwmon*/fan1_input"):
        try:
            rpm=int(Path(p).read_text())
            return rpm, str(Path(p).parent)
        except Exception: pass
    return None,None

def pwm_paths():
    return glob.glob("/sys/class/hwmon/hwmon*/pwm1")

def history_read():
    rows=[]
    if HISTORY.exists():
        try:
            for line in HISTORY.read_text().splitlines():
                try:
                    row=json.loads(line)
                    if time.time()-row["ts"]<=86400: rows.append(row)
                except Exception: pass
        except Exception: pass
    return rows

def history_append(row):
    HISTORY.parent.mkdir(parents=True,exist_ok=True)
    with open(HISTORY,"a") as f: f.write(json.dumps(row)+"\n")
    # Compact once the file grows beyond a day of 30-second samples.
    try:
        if HISTORY.stat().st_size>2_000_000:
            recent=[x for x in history_read() if time.time()-x["ts"]<=86400]
            HISTORY.write_text("".join(json.dumps(x)+"\n" for x in recent))
    except Exception: pass

class Card(QGroupBox):
    def __init__(self,title):
        super().__init__(title); self.value=QLabel("--")
        self.value.setStyleSheet("font-size:22px;font-weight:700;padding:7px")
        lay=QVBoxLayout(self); lay.addWidget(self.value)

class HistoryGraph(QWidget):
    WINDOWS={"1 hour":3600,"12 hours":43200,"24 hours":86400}
    def __init__(self,title,unit):
        super().__init__(); self.title=title; self.unit=unit; self.rows=[]; self.key="temp"; self.setMinimumHeight(190)
    def set_data(self,rows,key,seconds):
        now=time.time(); self.rows=[r for r in rows if now-r["ts"]<=seconds and r.get(key) is not None]
        self.key=key; self.update()
    def paintEvent(self,event):
        p=QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing)
        a=self.rect().adjusted(42,28,-12,-28)
        p.setPen(self.palette().text().color()); p.drawText(10,18,self.title)
        p.setPen(QPen(self.palette().mid().color(),1))
        for i in range(5):
            y=int(a.top()+i*a.height()/4); p.drawLine(a.left(),y,a.right(),y)
        if len(self.rows)<2:
            p.setPen(self.palette().text().color()); p.drawText(a,"Not enough saved samples yet"); return
        vals=[float(x[self.key]) for x in self.rows]; lo=min(vals); hi=max(vals)
        if hi-lo<1: hi=lo+1
        p.setPen(QPen(self.palette().highlight().color(),2))
        pts=[]
        start=self.rows[0]["ts"]; end=self.rows[-1]["ts"]; span=max(1,end-start)
        for row,v in zip(self.rows,vals):
            x=int(a.left()+(row["ts"]-start)/span*a.width())
            y=int(a.bottom()-(v-lo)/(hi-lo)*a.height()); pts.append((x,y))
        for x,y in zip(pts,pts[1:]): p.drawLine(x[0],x[1],y[0],y[1])
        p.setPen(self.palette().text().color())
        p.drawText(3,a.top()+5,f"{hi:.0f}"); p.drawText(3,a.bottom(),f"{lo:.0f}")
        p.drawText(a.left(),a.bottom()+19,f"{lo:.1f}–{hi:.1f} {self.unit}")

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__(); self.setWindowTitle("PiControl Center V3.7 CPU Edition.2")
        self.resize(1120,800); self.net0=psutil.net_io_counters()
        self.last_history=0; self.process=None
        self.rows=history_read()
        self.build_ui(); self.theme.setCurrentText(read_state().get("appearance","System theme")); self.apply_theme(self.theme.currentText()); self.timer=QTimer(self); self.timer.timeout.connect(self.refresh)
        self.timer.start(2000); self.refresh()

    def build_ui(self):
        tabs=QTabWidget(); self.setCentralWidget(tabs)
        dash=QWidget(); root=QVBoxLayout(dash)
        header=QHBoxLayout(); title=QLabel("PiControl Center")
        title.setStyleSheet("font-size:27px;font-weight:800")
        self.mode=QLabel("Starting…"); header.addWidget(title); header.addStretch(); header.addWidget(self.mode)
        root.addLayout(header)
        grid=QGridLayout(); self.cards={}
        labels=[("temp","CPU temperature"),("cpu","CPU load"),("ram","Memory"),
            ("disk","Root storage"),("freq","CPU frequency"),
            ("rpm","Fan RPM"),("network","Network throughput"),("uptime","System uptime")]
        for i,(k,label) in enumerate(labels):
            card=Card(label); self.cards[k]=card; grid.addWidget(card,i//3,i%3)
        root.addLayout(grid)
        graphbar=QHBoxLayout(); self.range=QComboBox(); self.range.addItems(["1 hour","12 hours","24 hours"])
        self.range.setCurrentText(read_state().get("history_range","1 hour"))
        graphbar.addWidget(QLabel("History range:")); graphbar.addWidget(self.range); graphbar.addStretch()
        root.addLayout(graphbar)
        self.temp_graph=HistoryGraph("CPU temperature history","°C")
        self.cpu_graph=HistoryGraph("CPU load history","%")
        root.addWidget(self.temp_graph); root.addWidget(self.cpu_graph)
        box=QGroupBox("Fan control"); c=QVBoxLayout(box); row=QHBoxLayout()
        self.auto=QPushButton("Automatic"); self.manual=QPushButton("Manual")
        self.winter=QPushButton("Winter boost"); self.summer=QPushButton("Summer boost"); self.stop=QPushButton("Stop boost")
        for b in (self.auto,self.manual,self.winter,self.summer,self.stop): row.addWidget(b)
        c.addLayout(row); self.slider=QSlider(Qt.Orientation.Horizontal); self.slider.setRange(0,255)
        self.slider_label=QLabel("Manual fan output: 0%"); c.addWidget(self.slider_label); c.addWidget(self.slider)
        root.addWidget(box); tabs.addTab(dash,"Dashboard")

        settings=QWidget(); form=QFormLayout(settings)
        self.on=QSpinBox(); self.on.setRange(40,85); self.off=QSpinBox(); self.off.setRange(30,80)
        self.winter_sec=QSpinBox(); self.winter_sec.setRange(10,7200)
        self.summer_sec=QSpinBox(); self.summer_sec.setRange(10,7200)
        self.emergency=QSpinBox(); self.emergency.setRange(65,90)
        for widget in (self.on,self.off,self.winter_sec,self.summer_sec,self.emergency):
            widget.setKeyboardTracking(False)
        saved=read_state()
        self.on.setValue(int(saved.get("auto_on",55)))
        self.off.setValue(int(saved.get("auto_off",45)))
        self.winter_sec.setValue(int(saved.get("winter_time",450)))
        self.summer_sec.setValue(int(saved.get("summer_time",900)))
        self.emergency.setValue(int(saved.get("emergency_temp",80)))
        for label,w in [("Fan ON temperature (°C)",self.on),("Fan OFF temperature (°C)",self.off),
            ("Winter boost duration (seconds)",self.winter_sec),("Summer boost duration (seconds)",self.summer_sec),
            ("Emergency full-fan threshold (°C)",self.emergency)]: form.addRow(label,w)
        self.cooling_hint=QLabel("Edit any value, then select Save cooling settings. Values are retained after restart.")
        form.addRow(self.cooling_hint)
        save=QPushButton("Save cooling settings"); form.addRow(save); tabs.addTab(settings,"Cooling")

        advanced=QWidget(); adv=QVBoxLayout(advanced)
        self.core_box=QGroupBox("Per-core CPU utilization"); self.core_layout=QGridLayout(self.core_box)
        self.core_bars=[]
        for i in range(psutil.cpu_count() or 4):
            label=QLabel(f"Core {i}"); bar=QProgressBar(); bar.setRange(0,100); bar.setFormat("%p%")
            self.core_layout.addWidget(label,i,0); self.core_layout.addWidget(bar,i,1); self.core_bars.append(bar)
        adv.addWidget(self.core_box)
        self.fan_health=QLabel("Fan health: checking…"); adv.addWidget(self.fan_health)
        cpu_time_row=QHBoxLayout()
        cpu_time_row.addWidget(QLabel("CPU benchmark duration (seconds):"))
        self.cpu_bench_seconds=QSpinBox(); self.cpu_bench_seconds.setRange(5,3600)
        self.cpu_bench_seconds.setValue(int(read_state().get("cpu_bench_seconds",60)))
        self.cpu_bench_seconds.setSuffix(" s")
        cpu_time_row.addWidget(self.cpu_bench_seconds); cpu_time_row.addStretch()
        adv.addLayout(cpu_time_row)
        self.bench_status=QLabel("CPU benchmark: idle"); adv.addWidget(self.bench_status)
        self.bench_button=QPushButton("Run CPU benchmark")
        self.bench_button.setToolTip("Runs a CPU stress test for the duration selected above.")
        adv.addWidget(self.bench_button)
        adv.addStretch(); tabs.addTab(advanced,"Advanced")

        diag=QWidget(); dl=QVBoxLayout(diag); theme_row=QHBoxLayout()
        self.theme=QComboBox(); self.theme.addItems(["System theme","Dark","Light"])
        theme_row.addWidget(QLabel("Appearance:")); theme_row.addWidget(self.theme); theme_row.addStretch()
        dl.addLayout(theme_row)
        self.report=QTextEdit(); self.report.setReadOnly(True)
        buttons=QHBoxLayout(); refresh=QPushButton("Refresh diagnostics"); export=QPushButton("Export system report")
        buttons.addWidget(refresh); buttons.addWidget(export); dl.addLayout(buttons); dl.addWidget(self.report)
        tabs.addTab(diag,"Diagnostics")

        self.auto.clicked.connect(lambda:self.set_mode("auto")); self.manual.clicked.connect(lambda:self.set_mode("manual"))
        self.slider.valueChanged.connect(self.slider_change)
        self.winter.clicked.connect(lambda:self.start_boost("winter")); self.summer.clicked.connect(lambda:self.start_boost("summer"))
        self.stop.clicked.connect(self.stop_boost); save.clicked.connect(self.save_settings)
        refresh.clicked.connect(self.update_report); export.clicked.connect(self.export_report)
        self.range.currentTextChanged.connect(self.save_history_range)
        self.theme.currentTextChanged.connect(self.apply_theme)
        self.bench_button.clicked.connect(self.run_benchmark)

    def set_mode(self,mode):
        s=read_state(); s["mode"]=mode; s["boost"]["active"]=False; write_state(s); self.refresh()
    def slider_change(self,v):
        self.slider_label.setText(f"Manual fan output: {round(v/255*100)}%")
        s=read_state()
        if s.get("mode")=="manual": s["manual_pwm"]=v; write_state(s)
    def start_boost(self,kind):
        s=read_state(); duration=s["winter_time"] if kind=="winter" else s["summer_time"]
        s["mode"]="auto"; s["boost"]={"active":True,"kind":kind,"started":time.time(),"duration":duration}
        write_state(s); self.refresh()
    def stop_boost(self):
        s=read_state(); s["boost"]["active"]=False; s["mode"]="auto"; write_state(s); self.refresh()
    def save_settings(self):
        if self.off.value()>=self.on.value():
            QMessageBox.warning(self,"Invalid thresholds","Fan OFF temperature must be lower than Fan ON temperature."); return
        s=read_state(); s.update(auto_on=self.on.value(),auto_off=self.off.value(),
            winter_time=self.winter_sec.value(),summer_time=self.summer_sec.value(),emergency_temp=self.emergency.value())
        write_state(s)
        saved=read_state()
        QMessageBox.information(self,"Saved",
            "Cooling settings saved successfully.\\n\\n"
            f"Fan ON: {saved['auto_on']} °C\\n"
            f"Fan OFF: {saved['auto_off']} °C\\n"
            f"Winter boost: {saved['winter_time']} seconds\\n"
            f"Summer boost: {saved['summer_time']} seconds\\n"
            f"Emergency threshold: {saved.get('emergency_temp',80)} °C")
    def refresh(self):
        s=read_state(); t=temp_c(); cpu=psutil.cpu_percent(); ram=psutil.virtual_memory(); disk=psutil.disk_usage("/")
        freq=cpu_freq(); rpm,fan_path=fan_data()
        net=psutil.net_io_counters(); rate=((net.bytes_recv-self.net0.bytes_recv)+(net.bytes_sent-self.net0.bytes_sent))/2048
        self.net0=net
        uptime=max(0, int(time.time()-psutil.boot_time()))
        days, rem = divmod(uptime, 86400)
        hours, rem = divmod(rem, 3600)
        minutes, _ = divmod(rem, 60)
        uptime_text=f"{days}d {hours:02d}h {minutes:02d}m"
        vals={"temp":f"{t:.1f} °C" if t is not None else "N/A","cpu":f"{cpu:.0f}%",
            "ram":f"{ram.percent:.0f}%","disk":f"{disk.percent:.0f}%",
            "freq":f"{freq:.0f} MHz" if freq else "N/A",
            "rpm":f"{rpm} RPM" if rpm is not None else "Not exposed","network":f"{rate:.1f} KB/s",
            "uptime":uptime_text}
        for k,v in vals.items(): self.cards[k].value.setText(v)
        if t is not None and time.time()-self.last_history>=30:
            row={"ts":time.time(),"temp":t,"cpu":cpu}
            history_append(row); self.rows.append(row); self.last_history=time.time()
        self.update_graphs()
        per=psutil.cpu_percent(percpu=True)
        for i,b in enumerate(self.core_bars):
            if i<len(per): b.setValue(int(per[i]))
        if fan_path:
            if rpm is not None and rpm==0:
                self.fan_health.setText("Fan health: WARNING — RPM is zero; check fan, wiring and PWM")
            elif rpm is not None:
                self.fan_health.setText(f"Fan health: RPM sensor responding ({rpm} RPM)")
            else: self.fan_health.setText("Fan health: PWM interface found; RPM feedback unavailable")
        else: self.fan_health.setText("Fan health: no fan RPM sensor detected; verify hardware interface")
        self.mode.setText("COOLING BOOST" if s.get("boost",{}).get("active") else s.get("mode","auto").upper())
        # Do not reload editable cooling fields during the 2-second dashboard refresh.
        # They are populated once at startup and remain under the user's control until Save.
        self.slider.blockSignals(True); self.slider.setValue(int(s.get("manual_pwm",0))); self.slider.blockSignals(False)
        self.slider.setEnabled(s.get("mode")=="manual")
        self.slider_label.setText(f"Manual fan output: {round(self.slider.value()/255*100)}%")
        self.update_report()

    def save_history_range(self,name):
        s=read_state()
        if s.get("history_range") != name:
            s["history_range"]=name
            write_state(s)
        self.update_graphs()

    def update_graphs(self):
        seconds={"1 hour":3600,"12 hours":43200,"24 hours":86400}.get(self.range.currentText(),3600)
        self.temp_graph.set_data(self.rows,"temp",seconds); self.cpu_graph.set_data(self.rows,"cpu",seconds)

    def update_report(self):
        rpm,path=fan_data()
        info=[f"Platform: {platform.platform()}",f"Architecture: {platform.machine()}",
            f"Kernel: {platform.release()}",f"Python: {platform.python_version()}",
            f"CPU temperature: {temp_c()} °C",f"CPU frequency: {cpu_freq()} MHz",
            f"Fan RPM: {rpm}",f"Fan sensor path: {path}",f"PWM candidates: {pwm_paths()}",
            f"Firmware throttling/undervoltage: {throttling()}"]
        try:
            r=subprocess.run(["systemctl","is-active","fan-control-v2.service"],capture_output=True,text=True,timeout=2)
            info.append("Fan daemon: "+(r.stdout.strip() or "unknown"))
        except Exception: info.append("Fan daemon: status unavailable")
        self.report.setPlainText("\n".join(info))

    def export_report(self):
        self.update_report()
        path,_=QFileDialog.getSaveFileName(self,"Export system report","PiControl_Report.txt","Text files (*.txt)")
        if path:
            Path(path).write_text("PiControl Center V3.7 CPU Edition.2\nGenerated: "+time.ctime()+"\n\n"+self.report.toPlainText()+"\n")
            QMessageBox.information(self,"Exported","System report saved.")

    def apply_theme(self,name):
        if name=="Dark":
            self.setStyleSheet("QWidget{background:#20242b;color:#e8eaf0;} QGroupBox{border:1px solid #586170;border-radius:8px;margin-top:8px;padding:8px;} QPushButton{background:#354052;padding:7px;border-radius:5px;} QTabBar::tab{padding:8px;}")
        elif name=="Light":
            self.setStyleSheet("QWidget{background:#f4f6f8;color:#20242b;} QGroupBox{border:1px solid #aab2bd;border-radius:8px;margin-top:8px;padding:8px;} QPushButton{background:#e1e6ec;color:#20242b;padding:7px;border-radius:5px;} QTabBar::tab{padding:8px;}")
        else:
            self.setStyleSheet("")
        if hasattr(self,"theme"):
            s=read_state()
            if s.get("appearance") != name:
                s["appearance"]=name
                write_state(s)

    def run_benchmark(self):
        if self.process and self.process.state()!=QProcess.ProcessState.NotRunning:
            QMessageBox.information(self,"Benchmark running","A benchmark is already running."); return
        if not shutil.which("stress-ng"):
            QMessageBox.warning(self,"Benchmark unavailable","stress-ng is not installed. Install it with: sudo apt install stress-ng"); return
        t=temp_c()
        if t is not None and t>=75:
            QMessageBox.warning(self,"Too hot",f"CPU is already {t:.1f}°C. Allow it to cool before benchmarking."); return
        duration=self.cpu_bench_seconds.value()
        s=read_state(); s["cpu_bench_seconds"]=duration; write_state(s)
        answer=QMessageBox.warning(self,"CPU stress test",
            f"This loads all CPU cores for {duration} seconds and increases heat. Ensure cooling and power are adequate. Continue?",
            QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No)
        if answer!=QMessageBox.StandardButton.Yes: return
        self.benchmark_kind="cpu"
        self.process=QProcess(self); self.process.setProgram("stress-ng")
        self.process.setArguments(["--cpu","0","--timeout",f"{duration}s","--metrics-brief"])
        self.process.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        self.benchmark_log=""
        self.process.readyReadStandardOutput.connect(self.benchmark_output)
        self.process.finished.connect(self.benchmark_finished)
        self.bench_status.setText(f"CPU benchmark: running for {duration} seconds…")
        self.bench_button.setEnabled(False); self.process.start()
    def benchmark_output(self):
        if self.process:
            chunk=bytes(self.process.readAllStandardOutput()).decode(errors="replace")
            self.benchmark_log += chunk
            self.bench_status.setText("Benchmark running… "+chunk.strip()[-140:])
    def benchmark_finished(self,code,status):
        self.bench_button.setEnabled(True)
        result=self.benchmark_log.strip() or "stress-ng did not return any output."
        self.bench_status.setText(f"CPU benchmark finished (exit code {code}).")
        QMessageBox.information(self,"CPU benchmark results",
            f"Exit code: {code}\\n\\n{result[-5000:]}")
        current=temp_c()
        if current is not None and current>=80:
            QMessageBox.warning(self,"Thermal warning","CPU temperature is at or above 80°C after the test. Stop workloads and check cooling.")

def main():
    app=QApplication(sys.argv); app.setStyle("Fusion")
    w=MainWindow(); w.show(); sys.exit(app.exec())
if __name__=="__main__": main()
