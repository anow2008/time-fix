# -*- coding: utf-8 -*-
from Plugins.Plugin import PluginDescriptor
from Screens.MessageBox import MessageBox
from Screens.ChoiceBox import ChoiceBox
from Screens.InputBox import InputBox
from Components.Input import Input
from Components.Pixmap import LoadPixmap
from Tools.Directories import resolveFilename, SCOPE_PLUGINS
import os, time

ANCHOR = "/tmp/timeguard.anchor"
LOG = "/tmp/timeguard.log"
GUARD_SCRIPT = "/tmp/timeguard_run.sh"

def sh(c):
    return os.popen(c + " 2>&1").read().strip()

def cleanup_old_timeguard():
    os.system("/etc/init.d/timeguard stop 2>/dev/null; killall timeguard.sh 2>/dev/null; rm -f /etc/rc3.d/S13timeguard /etc/init.d/timeguard /usr/bin/timeguard.sh")

def start_guard_loop():
    os.system("killall timeguard_run.sh 2>/dev/null")
    script = """#!/bin/sh
A=%s
LOG=%s
while true; do
  if [ -f "$A" ]; then
    set -- $(cat "$A")
    NOW=$(date +%%s)
    UP=$(cut -d. -f1 /proc/uptime)
    EXP=$(($1 + UP - $2))
    D=$((NOW - EXP))
    [ $D -lt 0 ] && D=$((0 - D))
    if [ $D -gt 3 ]; then
      date -s @$EXP >/dev/null 2>&1
      echo "$(date) corrected, diff $D" >> "$LOG"
    fi
  fi
  sleep 1
done
""" % (ANCHOR, LOG)
    with open(GUARD_SCRIPT, "w") as f:
        f.write(script)
    os.chmod(GUARD_SCRIPT, 0o755)
    os.system(GUARD_SCRIPT + " >/dev/null 2>&1 &")

def apply_time(epoch):
    epoch = int(epoch)
    out = []
    cleanup_old_timeguard()
    out.append("old timeguard removed")
    sh("date -s @%d" % epoch)
    up = sh("cut -d. -f1 /proc/uptime")
    open(ANCHOR, "w").write("%d %s\n" % (epoch, up))
    out.append("anchor saved")
    open("/etc/timestamp", "w").write(time.strftime("%Y%m%d%H%M%S", time.gmtime(epoch)) + "\n")
    out.append("/etc/timestamp written")
    for c in ("stb-hwclock save", "fake-hwclock save"):
        if sh("which " + c.split()[0]):
            out.append("%s: %s" % (c, sh(c) or "ok"))
        else:
            out.append(c.split()[0] + ": not found")
    start_guard_loop()
    out.append("guard loop started")
    out.append(time.strftime("Now: %Y-%m-%d %H:%M:%S", time.localtime()))
    return "\n".join(out)

def show(session, text):
    session.open(MessageBox, text, MessageBox.TYPE_INFO)

def from_net(session):
    if os.system("busybox ntpd -q -n -p pool.ntp.org >/dev/null 2>&1") == 0:
        show(session, apply_time(time.time()))
    else:
        show(session, "NTP failed. Check internet/DNS.")

def manual_cb(session, v):
    if not v:
        return
    try:
        e = time.mktime(time.strptime(v, "%Y%m%d%H%M"))
    except Exception:
        show(session, "Bad format. Use YYYYMMDDHHMM")
        return
    show(session, apply_time(e))

def status(session):
    t = "date: " + sh("date")
    t += "\nanchor: " + sh("cat " + ANCHOR)
    t += "\nlog:\n" + sh("tail -5 " + LOG)
    show(session, t)

def choice_cb(session, ch):
    if not ch:
        return
    k = ch[1]
    if k == "net":
        from_net(session)
    elif k == "man":
        session.openWithCallback(lambda v: manual_cb(session, v), InputBox,
            title="YYYYMMDDHHMM", text=time.strftime("%Y%m%d%H%M"), maxSize=12, type=Input.NUMBER)
    else:
        status(session)

def main(session, **kwargs):
    items = [("Sync from internet", "net"), ("Set manually", "man"), ("Status", "st")]
    session.openWithCallback(lambda ch: choice_cb(session, ch), ChoiceBox, title="TimeFix", list=items)

def Plugins(**kwargs):
    icon_path = resolveFilename(SCOPE_PLUGINS, "Extensions/TimeFix/plugin.png")
    icon = LoadPixmap(icon_path) if os.path.exists(icon_path) else None
    desc = {
        "name": "TimeFix",
        "description": "Fix date and time",
        "where": PluginDescriptor.WHERE_PLUGINMENU,
        "fnc": main,
    }
    if icon:
        desc["icon"] = icon
    return [PluginDescriptor(**desc)]
