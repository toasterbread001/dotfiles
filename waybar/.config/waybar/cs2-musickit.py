#!/usr/bin/env python3
import os, sys, json, time, re, glob, urllib.request

STEAM_ID = "76561199836337163"
API_KEY_FILE = os.path.expanduser("~/.config/waybar/steam_apikey.txt")
CACHE_FILE = os.path.expanduser("~/.cache/cs2_musickit.json")
CACHE_TTL = 600

def load_local_music_defs():
    bases = [
        os.path.expanduser("~/.local/share/Steam/steamapps/common/Counter-Strike Global Offensive/game/csgo"),
        "/mnt/*/SteamLibrary/steamapps/common/Counter-Strike Global Offensive/game/csgo"
    ]
    items_path = None
    for b in bases:
        for p in glob.glob(os.path.join(b, "scripts/items/items_game.txt")):
            if os.path.exists(p):
                items_path = p
                break
    music_map = {}
    if not items_path:
        return music_map
    try:
        txt = open(items_path, encoding="utf-8", errors="ignore").read()
        m_start = txt.find("\"music_definitions\"")
        if m_start != -1:
            sub = txt[m_start:m_start+150000]
            for m in re.finditer(r"\"(\d+)\"\s*\{[^}]*?\"name\"\s*\"([^\"]+)\"", sub, re.S):
                music_map[int(m.group(1))] = m.group(2)
    except Exception:
        pass
    return music_map

def fetch_from_web_api(api_key):
    host = "api." + "steampowered.com"
    url = f"https://{host}/IEconItems_730/GetPlayerItems/v1/?key={api_key}&steamid={STEAM_ID}"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    data = json.loads(urllib.request.urlopen(req, timeout=10).read().decode())
    result = data.get("result", {})
    if result.get("status") != 1:
        raise RuntimeError(result.get("statusDetail") or str(result.get("status")))

    music_defs = load_local_music_defs()
    equipped_kit = None
    all_kits = []

    for item in result.get("items", []):
        if item.get("defindex") == 1314:
            music_id = None
            for attr in item.get("attributes", []):
                if attr.get("defindex") == 166:
                    music_id = int(attr.get("value", 0))
            name = music_defs.get(music_id, f"Music Kit #{music_id}")
            all_kits.append(name)
            if item.get("equipped"):
                equipped_kit = name

    return equipped_kit or (all_kits[0] if all_kits else None), all_kits

def main():
    if not os.path.exists(API_KEY_FILE):
        print(json.dumps({"text": "   Нужен API key", "tooltip": f"Создай файл {API_KEY_FILE}"}))
        return

    api_key = open(API_KEY_FILE).read().strip()
    force = "--refresh" in sys.argv
    cached = {}
    if os.path.exists(CACHE_FILE):
        try:
            cached = json.load(open(CACHE_FILE))
        except Exception:
            cached = {}

    now = time.time()
    if force or not cached.get("active") or (now - cached.get("ts", 0) > CACHE_TTL):
        try:
            active, all_kits = fetch_from_web_api(api_key)
            if active:
                cached = {"ts": now, "active": active, "kits": all_kits}
                os.makedirs(os.path.dirname(CACHE_FILE), exist_ok=True)
                json.dump(cached, open(CACHE_FILE, "w"))
        except Exception as e:
            if not cached.get("active"):
                print(json.dumps({"text": "   API ошибка", "tooltip": str(e)}))
                return

    active = cached.get("active")
    if not active:
        print(json.dumps({"text": "   Стандартный кит", "tooltip": "Надет стандартный набор музыки CS2"}))
        return

    kits = cached.get("kits", [active])
    tooltip = f"Активный: {active}\n\nВ инвентаре:\n" + "\n".join(f"• {k}" for k in kits)
    print(json.dumps({"text": f"   {active}", "tooltip": tooltip}))

if __name__ == "__main__":
    main()
