import json, os, sys, urllib.request

# ===== SETTINGS: set to False to turn an alert off =====
NOTIFY_BOSS_SOON = True   # World Boss spawns in under 5 min
NOTIFY_BOSS_OPEN = True   # World Boss is open
NOTIFY_BUFF_ON   = True   # Global +25% Drop turned ON
NOTIFY_BUFF_OFF  = True   # Global +25% Drop turned OFF
BOSS_WARN_SEC    = 300    # "soon" = under this many seconds (300 = 5 min)
# ========================================================

STATUS_URL = "https://rockragnarok.com/edda/?module=xmas2026&action=status"
STATE_FILE = "state.json"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}  # default Python UA gets blocked by Cloudflare/Discord


def get_status():
    req = urllib.request.Request(STATUS_URL, headers=UA)
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)


def send(msg):
    body = json.dumps({"content": msg}).encode()
    req = urllib.request.Request(os.environ["DISCORD_WEBHOOK"], data=body,
                                 headers={**UA, "Content-Type": "application/json"})
    urllib.request.urlopen(req, timeout=20)


def snapshot(s):
    cd = int(s["wb_cd_remaining_sec"])
    return {
        "buff_active": bool(s["buff_active"]),
        "wb_open": bool(s["wb_open"]),
        "boss_soon": not s["wb_open"] and 0 < cd < BOSS_WARN_SEC,
    }


def alerts(s, now, last):
    """Compare this check with the last one. Only changes produce a message."""
    was = lambda k: last.get(k, False)
    msgs = []
    if now["buff_active"] and not was("buff_active") and NOTIFY_BUFF_ON:
        msgs.append(f"🎄 Global +25% Drop is **ON** ({int(s['buff_remaining_sec']) // 60} min left)")
    if not now["buff_active"] and was("buff_active") and NOTIFY_BUFF_OFF:
        msgs.append("Global +25% Drop is **OFF**")
    if now["boss_soon"] and not was("boss_soon") and NOTIFY_BOSS_SOON:
        cd = int(s["wb_cd_remaining_sec"])
        msgs.append(f"⚠️ World Boss spawns in **{cd // 60}m {cd % 60}s**")
    if now["wb_open"] and not was("wb_open") and NOTIFY_BOSS_OPEN:
        msgs.append("💀 World Boss is **OPEN**")
    return msgs


def main():
    try:
        with open(STATE_FILE) as f:
            last = json.load(f)
    except FileNotFoundError:
        last = {}
    s = get_status()
    now = snapshot(s)
    for msg in alerts(s, now, last):
        send(msg)
    if now != last:  # save only when something changed
        with open(STATE_FILE, "w") as f:
            json.dump(now, f)


def selftest():
    s = {"buff_active": True, "buff_remaining_sec": 900, "wb_open": False, "wb_cd_remaining_sec": 200}
    now = snapshot(s)
    assert len(alerts(s, now, {})) == 2                     # buff on + boss soon
    assert alerts(s, now, now) == []                        # nothing changed -> silent
    s2 = {**s, "buff_active": False, "wb_open": True, "wb_cd_remaining_sec": 0}
    m = alerts(s2, snapshot(s2), now)
    assert "OFF" in m[0] and "OPEN" in m[1] and len(m) == 2  # buff off + boss open
    print("selftest ok")


if __name__ == "__main__":
    selftest() if "test" in sys.argv else main()
