"""Expands {{go:Place|Label}} and {{places}} in template.html into index.html.

Place is a name from data/places-*.json (the shared Google Maps lists) or data/extra-places.json.
Its coordinates give the map links, data/names-zh.json gives the Chinese name and address for the
driver card, and the lists' ❤️ reactions give the heart badge.

Checks first and writes nothing if any fail: every Place is known, every day stop has map buttons,
and every hearted list place is in a day or in the "Left out" section.
"""
import html, json, math, re, sys
from pathlib import Path
from urllib.parse import quote

root = Path(__file__).parent
data = root / "data"
LISTS = {"tpe": "Taipei list", "khh": "Kaohsiung list", "tnn": "Tainan list"}
listed = {}
for key in LISTS:
    for p in json.loads((data / f"places-{key}.json").read_text()):
        p["list"] = key
        listed[p["name"]] = p
extra = {p["name"]: p for p in json.loads((data / "extra-places.json").read_text())}
known = {**extra, **listed}
zh = json.loads((data / "names-zh.json").read_text())

# Area centres for "Places by area"; a place joins the nearest one within 2.5 km.
AREAS = [
    ("zhongshan", "Zhongshan and Nanxi", "中山 · 南西", 25.0530, 121.5230),
    ("ningxia", "Ningxia and Dadaocheng", "寧夏 · 大稻埕", 25.0560, 121.5120),
    ("station", "Taipei Main Station", "台北車站", 25.0490, 121.5150),
    ("ximen", "Ximending and Wanhua", "西門町 · 萬華", 25.0420, 121.5040),
    ("huashan", "Huashan and Shandao Temple", "華山 · 善導寺", 25.0440, 121.5280),
    ("yongkang", "Yongkang Street and Da'an", "永康街 · 大安", 25.0320, 121.5300),
    ("nanjing", "Nanjing East Road", "南京東路", 25.0520, 121.5420),
    ("east", "East District", "東區", 25.0420, 121.5500),
    ("songshan", "Songshan and Xinyi", "松山 · 信義", 25.0410, 121.5640),
    ("linjiang", "Linjiang and south Da'an", "臨江街 · 大安南", 25.0270, 121.5520),
    ("shilin", "Shilin", "士林", 25.0880, 121.5240),
    ("khh-harbour", "Kaohsiung harbour", "駁二 · 鹽埕 · 旗津", 22.6200, 120.2800),
    ("khh-centre", "Kaohsiung centre", "高雄車站 · 美麗島", 22.6330, 120.3000),
    ("khh-north", "Kaohsiung Arena", "巨蛋", 22.6680, 120.3010),
    ("khh-south", "Kaohsiung south", "夢時代", 22.5950, 120.3060),
    ("tainan", "Tainan", "台南", 22.9950, 120.1950),
]


def km(a, b, c, d):
    return math.hypot((a - c) * 111, (b - d) * 111 * math.cos(math.radians(a)))


def area_of(p):
    best = min(AREAS, key=lambda a: km(p["lat"], p["lng"], a[3], a[4]))
    return best[0] if km(p["lat"], p["lng"], best[3], best[4]) <= 2.5 else "far"


def hearts(name):
    n = listed.get(name, {}).get("hearts", 0)
    return f'<span class="hearts" title="{n} ❤️ on the list">{"❤️" * n}</span>' if n else ""


def zh_name(name):
    return (zh.get(name) or ["", ""])[0]


def go_html(name, label=""):
    p = known[name]
    q = quote(name)
    z, addr = zh.get(name) or ["", ""]
    driver = z or name
    return (
        f'<span class="go"><a class="mapl" href="https://www.google.com/maps/search/{q}/@{p["lat"]},{p["lng"]},17z" target="_blank" rel="noopener">Google Maps</a>'
        f'<a class="mapl" href="https://maps.apple.com/?q={q}&amp;ll={p["lat"]},{p["lng"]}" target="_blank" rel="noopener">Apple Maps</a>'
        f'<button type="button" class="drv" data-zh="{html.escape(driver)}" data-addr="{html.escape(addr)}" data-en="{html.escape(label or name)}">Show driver</button></span>'
    )


def go(m):
    name, label = (m.group(1).split("|") + [""])[:2]
    return go_html(name.strip(), label.strip())


def heart_tag(m):
    return hearts(m.group(1).strip())


def place_list(day_of):
    groups = {a[0]: [] for a in AREAS}
    groups["far"] = []
    for name, p in listed.items():
        groups[area_of(p)].append(p)
    out, nav = [], []
    meta = {a[0]: a for a in AREAS}
    meta["far"] = ("far", "Too far for this trip", "", 0, 0)
    for aid, items in groups.items():
        if not items:
            continue
        items.sort(key=lambda p: (not day_of.get(p["name"]), -p["hearts"], p["name"]))
        rows = []
        for p in items:
            days = day_of.get(p["name"])
            tag = ("Day " + ", ".join(str(d) for d in sorted(days))) if days else "Backup"
            bk = "" if days else " bk"
            z = zh_name(p["name"])
            zspan = f'<span class="zh">{html.escape(z)}</span>' if z and z != p["name"] else ""
            note = f'<p>{html.escape(p["note"])}</p>' if p["note"] else ""
            rows.append(f'<li><b>{html.escape(p["name"])}{zspan}</b>{hearts(p["name"])}<span class="tag{bk}">{tag}</span>{note}{go_html(p["name"])}</li>')
        _, en, zh_area, *_ = meta[aid]
        sub = f"<span>{html.escape(zh_area)}</span>" if zh_area else ""
        nav.append(f'<a href="#a-{aid}">{html.escape(en)}</a>')
        out.append(f'<details class="area" id="a-{aid}"><summary><h3>{html.escape(en)}</h3>{sub}</summary><ul class="pl">{"".join(rows)}</ul></details>')
    return f'<nav class="areas" aria-label="Areas">{"".join(nav)}</nav>' + "\n".join(out)


def check(src):
    problems = []
    for m in re.finditer(r"\{\{(?:go|heart):([^}|]*)", src):
        n = m.group(1).strip()
        if n not in known:
            problems.append(f"{n}: not in data/places-*.json or data/extra-places.json")
        elif m.group(0).startswith("{{go") and n not in zh:
            problems.append(f"{n}: no Chinese name in data/names-zh.json (driver card)")
    for art in re.finditer(r'<article class="day" id="d(\d+)".*?</article>', src, re.S):
        for li in re.findall(r"<li class=\"t-(?:do|eat|shop|drink|stay)\b.*?</li>", art.group(0), re.S):
            if "{{go:" not in li:
                h4 = re.search(r"<h4>(.*?)</h4>", li, re.S)
                problems.append(f"Day {art.group(1)}: no map buttons for {re.sub('<[^>]+>', '', h4.group(1) if h4 else li)[:60]}")
    days_src = "".join(re.findall(r'<article class="day".*?</article>', src, re.S))
    left = re.search(r'<section[^>]*id="left".*?</section>', src, re.S)
    left_src = left.group(0) if left else ""
    for name, p in listed.items():
        if p["hearts"] and f"{{{{go:{name}" not in days_src and name not in left_src:
            problems.append(f'{name} ({"❤️" * p["hearts"]}): hearted but in no day and not in "Left out"')
    return problems


src = (root / "template.html").read_text()
problems = check(src)
if problems:
    print("\n".join(problems), file=sys.stderr)
    sys.exit(f"build.py: {len(problems)} problem(s), index.html not written")
day_of = {}
for art in re.finditer(r'<article class="day" id="d(\d+)".*?</article>', src, re.S):
    for n in re.findall(r"\{\{go:([^}|]*)", art.group(0)):
        day_of.setdefault(n.strip(), set()).add(int(art.group(1)))
out = src.replace("{{places}}", place_list(day_of))
out = re.sub(r"\{\{heart:([^}]+)\}\}", heart_tag, out)


def li_hearts(m):
    li = m.group(0)
    g = re.search(r"\{\{go:([^}|]*)", li)
    return li.replace("</h4>", hearts(g.group(1).strip()) + "</h4>", 1) if g and "<h4>" in li else li


out = re.sub(r'<li class="t-[^"]*">.*?</li>', li_hearts, out, flags=re.S)
out = re.sub(r"\{\{go:([^}]+)\}\}", go, out)
(root / "index.html").write_text(out)
print("index.html written")
