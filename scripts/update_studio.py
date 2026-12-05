import json, os, urllib.request, urllib.parse, xml.etree.ElementTree as ET
from collections import Counter
from datetime import datetime
from zoneinfo import ZoneInfo
from pathlib import Path

path = Path("assets/nobad-studio.svg")
ET.register_namespace("", "http://www.w3.org/2000/svg")
tree = ET.parse(path)
root = tree.getroot()
nodes = {e.get("id"): e for e in root.iter() if e.get("id")}
def put(key, value):
    nodes[key].text = str(value)
def get(url, github=False):
    headers = {"User-Agent": "NOBAD-Pixel-Studio"}
    if github and os.getenv("GH_TOKEN"):
        headers["Authorization"] = "Bearer " + os.environ["GH_TOKEN"]
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=20) as response:
        return json.load(response)

now = datetime.now(ZoneInfo("Asia/Kolkata"))
put("clock", "IST / " + now.strftime("%H:%M"))
day = 6 <= now.hour < 18
nodes["sky"][0].set("fill", "#527a9a" if day else "#15243a")
nodes["stars"].set("visibility", "hidden" if day else "visible")
nodes["moon"].set("visibility", "hidden" if day else "visible")
try:
    # Public reference city, not device location.
    w = get("https://api.open-meteo.com/v1/forecast?latitude=26.85&longitude=80.95&current=temperature_2m,weather_code")["current"]
    code = w["weather_code"]
    condition = "CLEAR" if code == 0 else "CLOUD" if code <= 3 else "FOG" if code <= 48 else "RAIN" if code <= 67 or 80 <= code <= 82 else "SNOW" if code <= 77 or code in (85,86) else "STORM"
    put("weather", f"{w['temperature_2m']:.0f}C {condition}")
    nodes["rain"].set("visibility", "visible" if condition in ("RAIN","STORM") else "hidden")
except Exception as e:
    print("Weather unavailable:", e)
    put("weather", "UNAVAILABLE")
try:
    events = get("https://api.github.com/users/AryanGupta-234/events/public?per_page=100", True)
    pushes = [e for e in events if e["type"] == "PushEvent" and e["repo"]["name"].lower() != "aryangupta-234/aryangupta-234"]
    if pushes:
        e = pushes[0]
        sha = e["payload"].get("head", "")
        name = e["repo"]["name"].split("/")[-1]
        put("commit", (sha[:7] + " " + name)[:21])
    else:
        put("commit", "NO RECENT PUBLIC PUSH")
except Exception as e:
    print("Activity unavailable:", e)
    put("commit", "DATA UNAVAILABLE")
try:
    counts = Counter()
    for page in range(1, 11):
        repos = get(f"https://api.github.com/users/AryanGupta-234/repos?per_page=100&page={page}", True)
        counts.update(r["language"] for r in repos if r.get("language") and not r["fork"])
        if len(repos) < 100:
            break
    for i in range(1,4):
        put(f"lang{i}", "--")
    for i,(lang,n) in enumerate(counts.most_common(3),1):
        put(f"lang{i}", f"{lang[:10]} {n}")
except Exception as e:
    print("Languages unavailable:", e)
    for i in range(1,4):
        put(f"lang{i}", "--")
tree.write(path, encoding="unicode")

# Keep the reference-inspired room in the README in sync with the same public snapshot.
room_path = Path("assets/night-shift.svg")
if room_path.is_file():
    room_tree = ET.parse(room_path)
    room = {node.get("id"): node for node in room_tree.getroot().iter() if node.get("id")}
    for target, source in (("roomPush", "commit"), ("roomWeather", "weather"),
                           ("roomLang1", "lang1"), ("roomLang2", "lang2")):
        if target in room:
            room[target].text = nodes[source].text
    if "roomRain" in room:
        room["roomRain"].set("visibility", nodes["rain"].get("visibility", "hidden"))
    room_tree.write(room_path, encoding="unicode")
