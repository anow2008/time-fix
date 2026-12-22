# -*- coding: utf-8 -*-
from Plugins.Plugin import PluginDescriptor
from Screens.MessageBox import MessageBox
from Screens.ChoiceBox import ChoiceBox
from Screens.InputBox import InputBox
from Components.Input import Input
import os, time

STATE_FILE = "/etc/enigma2/timeguard.state"
ANCHOR_FILE = "/tmp/timeguard.anchor"
LOG_FILE = "/tmp/timeguard.log"

def sh(c):
    return os.popen(c + " 2>&1").read().strip()

def get_uptime():
    try:
        return int(float(open("/proc/uptime").read().split()[0]))
    except Exception:
        return 0

def apply_time(epoch, src="manual"):
    epoch = int(epoch)
    out = []
    rc = os.system("date -s @%d >/dev/null 2>&1" % epoch)
    out.append("date -s: %s" % ("ok" if rc == 0 else "failed"))

    up = get_uptime()
    open(ANCHOR_FILE, "w").write("%d %d %s\n" % (epoch, up, src))
    open(STATE_FILE, "w").write("EPOCH=%d\nSRC=%s\n" % (epoch, src))
    out.append("anchor & state saved (%s)" % src)

    open("/etc/timestamp", "w").write(time.strftime("%Y%m%d%H%M%S", time.gmtime(epoch)) + "\n")
    out.append("/etc/timestamp written")

    for c in ("stb-hwclock save", "fake-hwclock save"):
        bin_name = c.split()[0]
        if sh("command -v " + bin_name):
            out.append("%s: %s" % (c, sh(c) or "ok"))
        else:
            out.append(bin_name + ": not found")

    out.append(time.strftime("Now: %Y-%m-%d %H:%M:%S", time.localtime()))
    return "\n".join(out)

def show(session, text):
    session.open(MessageBox, text, MessageBox.TYPE_INFO)

def from_net(session):
    if os.system("busybox ntpd -q -n -p pool.ntp.org >/dev/null 2>&1") == 0:
        show(session, apply_time(time.time(), src="ntp"))
    else:
        show(session, "NTP failed. Check internet/DNS.")

def manual_cb(session, v):
    if not v:
        return
    try:
        e = time.mktime(time.strptime(v.strip(), "%Y%m%d%H%M"))
    except Exception:
        show(session, "Bad format. Use YYYYMMDDHHMM")
        return
    show(session, apply_time(e, src="manual"))

def status(session):
    t = "date: " + sh("date")
    t += "\nanchor: " + (sh("cat " + ANCHOR_FILE) or "none")
    t += "\nstate: " + (sh("cat " + STATE_FILE) or "none")
    t += "\nlog:\n" + (sh("tail -5 " + LOG_FILE) or "empty")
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
    return [PluginDescriptor(name="TimeFix", description="Fix date and time",
            where=PluginDescriptor.WHERE_PLUGINMENU, fnc=main)]
