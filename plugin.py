# -*- coding: utf-8 -*-
from Plugins.Plugin import PluginDescriptor
from Screens.MessageBox import MessageBox
from Screens.ChoiceBox import ChoiceBox
from Screens.InputBox import InputBox
from Components.Input import Input
from enigma import eTimer
import os
import time
import threading

STATE_FILE = "/etc/enigma2/timeguard.state"
ANCHOR_FILE = "/tmp/timeguard.anchor"
LOG_FILE = "/tmp/timeguard.log"

_guard_timer = None
_ntp_started = False


def sh(c):
    return os.popen(c + " 2>&1").read().strip()


def log_msg(msg):
    try:
        with open(LOG_FILE, "a") as f:
            f.write("%s %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), msg))
    except Exception:
        pass


def get_uptime():
    try:
        with open("/proc/uptime") as f:
            return int(float(f.read().split()[0]))
    except Exception:
        return 0


def read_anchor():
    try:
        with open(ANCHOR_FILE) as f:
            parts = f.read().split()
            if len(parts) >= 2:
                return int(parts[0]), int(parts[1])
    except Exception:
        pass
    return None, None


def read_state():
    data = {}
    try:
        with open(STATE_FILE) as f:
            for line in f:
                if "=" in line:
                    k, v = line.strip().split("=", 1)
                    data[k] = v
    except Exception:
        pass
    return data


def apply_time(epoch, src="manual"):
    epoch = int(epoch)
    out = []
    rc = os.system("date -s @%d >/dev/null 2>&1" % epoch)
    out.append("date -s: %s" % ("ok" if rc == 0 else "failed"))

    up = get_uptime()
    with open(ANCHOR_FILE, "w") as f:
        f.write("%d %d %s\n" % (epoch, up, src))
    with open(STATE_FILE, "w") as f:
        f.write("EPOCH=%d\nSRC=%s\n" % (epoch, src))
    out.append("anchor & state saved (%s)" % src)

    with open("/etc/timestamp", "w") as f:
        f.write(time.strftime("%Y%m%d%H%M%S", time.gmtime(epoch)) + "\n")
    out.append("/etc/timestamp written")

    for c in ("stb-hwclock save", "fake-hwclock save"):
        bin_name = c.split()[0]
        if sh("command -v " + bin_name):
            out.append("%s: %s" % (c, sh(c) or "ok"))
        else:
            out.append(bin_name + ": not found")

    out.append(time.strftime("Now: %Y-%m-%d %H:%M:%S", time.localtime()))
    return "\n".join(out)


def _guard_tick():
    anch_epoch, anch_up = read_anchor()
    if anch_epoch is not None and anch_up is not None:
        now = int(time.time())
        up = get_uptime()
        exp = anch_epoch + up - anch_up
        diff = abs(now - exp)
        if diff > 3:
            os.system("date -s @%d >/dev/null 2>&1" % exp)
            log_msg("corrected, diff %d" % diff)


def _ntp_worker():
    st = read_state()
    if st.get("SRC") == "manual":
        return
    for _ in range(6):
        if os.system("busybox ntpd -q -n -p pool.ntp.org >/dev/null 2>&1") == 0:
            now = int(time.time())
            up = get_uptime()
            with open(ANCHOR_FILE, "w") as f:
                f.write("%d %d ntp\n" % (now, up))
            with open(STATE_FILE, "w") as f:
                f.write("EPOCH=%d\nSRC=ntp\n" % now)
            log_msg("anchor from ntp")
            break
        time.sleep(10)


def autostart(reason, **kwargs):
    global _guard_timer, _ntp_started
    if reason == 0:
        # استعادة آخر وقت محفوظ عند الإقلاع إذا لم يوجد anchor
        if not os.path.exists(ANCHOR_FILE):
            st = read_state()
            if "EPOCH" in st:
                try:
                    ep = int(st["EPOCH"])
                    src = st.get("SRC", "saved")
                    os.system("date -s @%d >/dev/null 2>&1" % ep)
                    up = get_uptime()
                    with open(ANCHOR_FILE, "w") as f:
                        f.write("%d %d %s\n" % (ep, up, src))
                    log_msg("restored from state (%s)" % src)
                except Exception:
                    pass

        # تشغيل فحص NTP في الخلفية مرة واحدة عند الإقلاع
        if not _ntp_started:
            _ntp_started = True
            t = threading.Thread(target=_ntp_worker)
            t.daemon = True
            t.start()

        # تشغيل المراقب الدوري كل 5 ثوانٍ
        if _guard_timer is None:
            _guard_timer = eTimer()
            _guard_timer.callback.append(_guard_tick)
            _guard_timer.start(5000, False)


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
    items = [("Sync from internet", "net"), ("Set manually", "man"), ("Status", "st")]
    session.openWithCallback(
        lambda ch: choice_cb(session, ch),
        ChoiceBox,
        title="TimeFix",
        list=items,
    )


def Plugins(**kwargs):
    return [
        PluginDescriptor(
            name="TimeFix",
            description="Fix date and time",
            where=PluginDescriptor.WHERE_PLUGINMENU,
            fnc=main,
        ),
        PluginDescriptor(
            where=PluginDescriptor.WHERE_AUTOSTART,
            fnc=autostart,
        ),
    ]
