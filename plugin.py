# -*- coding: utf-8 -*-
from Plugins.Plugin import PluginDescriptor
from Screens.Screen import Screen
from Screens.MessageBox import MessageBox
from Components.ActionMap import ActionMap
from Components.config import ConfigInteger, ConfigClock, getConfigListEntry
from Components.ConfigList import ConfigListScreen
from Components.Label import Label
import os
import subprocess
import time
import datetime

ANCHOR = "/tmp/timeguard.anchor"
LOG = "/tmp/timeguard.log"
GUARD = "/tmp/timeguard_run.sh"


def sh(cmd):
    try:
        p = subprocess.Popen(cmd, shell=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        out, _ = p.communicate()
        return out.decode("utf-8", errors="ignore").strip()
    except Exception:
        return ""


def start_guard():
    if sh("pidof timeguard_run.sh tfboot.sh timeguard.sh"):
        return "guard already running"
    lines = [
        "#!/bin/sh",
        'A="%s"' % ANCHOR,
        'LOG="%s"' % LOG,
        "while true; do",
        '  if [ -f "$A" ]; then',
        '    set -- $(cat "$A")',
        "    NOW=$(date +%s)",
        "    UP=$(cut -d. -f1 /proc/uptime)",
        "    EXP=$(($1 + UP - $2))",
        "    D=$((NOW - EXP))",
        "    [ $D -lt 0 ] && D=$((0 - D))",
        "    if [ $D -gt 3 ]; then",
        "      date -s @$EXP >/dev/null 2>&1",
        '      echo "$(date) corrected, diff $D" >> "$LOG"',
        "    fi",
        "  fi",
        "  sleep 1",
        "done",
    ]
    with open(GUARD, "w") as f:
        f.write("\n".join(lines) + "\n")
    os.chmod(GUARD, 0o755)
    sh("nohup %s >/dev/null 2>&1 &" % GUARD)
    return "guard started"


def apply_time(epoch):
    epoch = int(epoch)
    out = []
    out.append("date -s: " + (sh("date -s @%d" % epoch) or "ok"))
    up = sh("cut -d. -f1 /proc/uptime") or "0"
    with open(ANCHOR, "w") as f:
        f.write("%d %s\n" % (epoch, up))
    out.append("anchor saved")
    try:
        with open("/etc/timestamp", "w") as f:
            f.write(time.strftime("%Y%m%d%H%M%S", time.gmtime(epoch)) + "\n")
        out.append("/etc/timestamp written")
    except Exception as e:
        out.append("timestamp error: %s" % e)
    for c in ("stb-hwclock save", "fake-hwclock save"):
        name = c.split()[0]
        if sh("command -v " + name):
            out.append("%s: %s" % (c, sh(c) or "ok"))
        else:
            out.append(name + ": not found")
    out.append(start_guard())
    out.append(time.strftime("Now: %d/%m/%Y %H:%M:%S", time.localtime()))
    return "\n".join(out)


class TimeFixScreen(ConfigListScreen, Screen):
    skin = """
    <screen name="TimeFixScreen" position="center,center" size="700,420" title="TimeFix">
        <widget name="config" position="20,20" size="660,240" scrollbarMode="showOnDemand" />
        <widget name="info" position="20,290" size="660,110" font="Regular;24" />
    </screen>"""

    def __init__(self, session):
        Screen.__init__(self, session)
        now = time.localtime()
        self.day = ConfigInteger(default=now.tm_mday, limits=(1, 31))
        self.month = ConfigInteger(default=now.tm_mon, limits=(1, 12))
        self.year = ConfigInteger(default=now.tm_year, limits=(2020, 2099))
        self.clock = ConfigClock(default=time.time())
        entries = [
            getConfigListEntry("Day (1-31)", self.day),
            getConfigListEntry("Month (1-12)", self.month),
            getConfigListEntry("Year", self.year),
            getConfigListEntry("Time (hour : minute)", self.clock),
        ]
        ConfigListScreen.__init__(self, entries, session=session)
        self["info"] = Label("Green / OK = Save and apply\nRed / Exit = Cancel\nUse number keys to type values")
        self["actions"] = ActionMap(
            ["SetupActions", "ColorActions"],
            {"green": self.save, "ok": self.save, "red": self.close, "cancel": self.close},
            -2,
        )

    def save(self):
        try:
            hh, mm = self.clock.value
            dt = datetime.datetime(self.year.value, self.month.value, self.day.value, int(hh), int(mm))
            epoch = time.mktime(dt.timetuple())
        except Exception:
            self.session.open(MessageBox, "Invalid date or time", MessageBox.TYPE_ERROR)
            return
        self.session.open(MessageBox, apply_time(epoch), MessageBox.TYPE_INFO)


def main(session, **kwargs):
    session.open(TimeFixScreen)


def Plugins(**kwargs):
    return [PluginDescriptor(
        name="TimeFix",
        description="Set date and time manually",
        where=PluginDescriptor.WHERE_PLUGINMENU,
        icon="plugin.png",
        fnc=main,
    )]
