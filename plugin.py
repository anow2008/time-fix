# -*- coding: utf-8 -*-
from Plugins.Plugin import PluginDescriptor
from Screens.MessageBox import MessageBox
from Screens.ChoiceBox import ChoiceBox
from Screens.InputBox import InputBox
from Components.Input import Input
import os
import subprocess
import time

ANCHOR = "/tmp/timeguard.anchor"
LOG = "/tmp/timeguard.log"
GUARD_SCRIPT = "/tmp/timeguard_run.sh"


def sh(cmd):
    try:
        proc = subprocess.Popen(
            cmd,
            shell=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
        )
        out, _ = proc.communicate()
        return out.decode("utf-8", errors="ignore").strip()
    except Exception:
        return ""


def cleanup_old_timeguard():
    sh(
        "/etc/init.d/timeguard stop 2>/dev/null; "
        "killall timeguard.sh 2>/dev/null; "
        "rm -f /etc/rc3.d/S13timeguard /etc/init.d/timeguard /usr/bin/timeguard.sh"
    )


def start_guard_loop():
    sh("killall timeguard_run.sh 2>/dev/null")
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
    with open(GUARD_SCRIPT, "w") as f:
        f.write("\n".join(lines) + "\n")
    os.chmod(GUARD_SCRIPT, 0o755)
    sh("nohup %s >/dev/null 2>&1 &" % GUARD_SCRIPT)


def apply_time(epoch):
    epoch = int(epoch)
    out = []

    cleanup_old_timeguard()
    out.append("old timeguard removed")

    rc = sh("date -s @%d" % epoch)
    out.append("date -s: %s" % (rc or "ok"))

    up = sh("cut -d. -f1 /proc/uptime") or "0"
    with open(ANCHOR, "w") as f:
        f.write("%d %s\n" % (epoch, up))
    out.append("anchor saved")

    with open("/etc/timestamp", "w") as f:
        f.write(time.strftime("%Y%m%d%H%M%S", time.gmtime(epoch)) + "\n")
    out.append("/etc/timestamp written")

    for c in ("stb-hwclock save", "fake-hwclock save"):
        cmd = c.split()[0]
        if sh("command -v " + cmd):
            out.append("%s: %s" % (c, sh(c) or "ok"))
        else:
            out.append(cmd + ": not found")

    start_guard_loop()
    out.append("guard loop started")
    out.append(time.strftime("Now: %Y-%m-%d %H:%M:%S", time.localtime()))
    return "\n".join(out)


def show(session, text):
    session.open(MessageBox, text, MessageBox.TYPE_INFO)


def from_net(session):
    if sh("busybox ntpd -q -n -p pool.ntp.org") == "" or sh("command -v ntpd"):
        rc = subprocess.call(["busybox", "ntpd", "-q", "-n", "-p", "pool.ntp.org"])
        if rc == 0:
            show(session, apply_time(time.time()))
            return
    show(session, "NTP failed. Check internet/DNS.")


def manual_cb(session, value):
    if not value:
        return
    try:
        epoch = time.mktime(time.strptime(value.strip(), "%Y%m%d%H%M"))
    except Exception:
        show(session, "Bad format. Use YYYYMMDDHHMM")
        return
    show(session, apply_time(epoch))


def status(session):
    lines = [
        "date: " + (sh("date") or "unknown"),
        "anchor: " + (sh("cat " + ANCHOR) or "none"),
        "log:\n" + (sh("tail -5 " + LOG) or "empty"),
    ]
    show(session, "\n".join(lines))


def choice_cb(session, choice):
    if not choice:
        return
    key = choice[1]
    if key == "net":
        from_net(session)
    elif key == "man":
        session.openWithCallback(
            lambda v: manual_cb(session, v),
            InputBox,
            title="YYYYMMDDHHMM",
            text=time.strftime("%Y%m%d%H%M"),
            maxSize=12,
            type=Input.NUMBER,
        )
    else:
        status(session)


def main(session, **kwargs):
    items = [
        ("Sync from internet", "net"),
        ("Set manually", "man"),
        ("Status", "st"),
    ]
    session.openWithCallback(
        lambda ch: choice_cb(session, ch),
        ChoiceBox,
        title="TimeFix",
        list=items,
    )


def Plugins(**kwargs):
    plugin_dir = os.path.dirname(os.path.abspath(__file__))
    icon_path = os.path.join(plugin_dir, "plugin.png")
    kwargs_desc = {
        "name": "TimeFix",
        "description": "Fix date and time",
        "where": PluginDescriptor.WHERE_PLUGINMENU,
        "fnc": main,
    }
    if os.path.isfile(icon_path) and os.path.getsize(icon_path) > 0:
        kwargs_desc["icon"] = "plugin.png"
    return [PluginDescriptor(**kwargs_desc)]
