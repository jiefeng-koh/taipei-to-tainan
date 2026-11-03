"""Parse a shared Google Maps list dump (window.APP_INITIALIZATION_STATE, saved as JSON) into a places file with heart counts.
Usage: python3 parse.py <dump.json> <out.json>"""
import json, re, sys
raw = json.load(open(sys.argv[1]))           # evaluate() result: a JSON string
state = json.loads(raw) if isinstance(raw, str) else raw
places = []
def walk(x):
    if isinstance(x, str) and x.startswith(")]}'"):
        try: walk(json.loads(x[4:].lstrip()))
        except Exception: pass
        return
    if isinstance(x, list):
        # place entry: [null, [null,null,fulladdr,null,addr,[null,null,lat,lng],ids,...], name, note, ...]
        if len(x) > 5 and x[0] is None and isinstance(x[1], list) and len(x[1]) > 5 \
           and isinstance(x[1][5], list) and len(x[1][5]) == 4 and isinstance(x[2], str):
            reacts = []
            def r(y):
                if isinstance(y, list):
                    if len(y) >= 4 and y[0] == 3 and isinstance(y[3], str) and isinstance(y[2], str): reacts.append(y[3]); return
                    for z in y: r(z)
            r(x[7] if len(x) > 7 else None)
            places.append(dict(name=x[2], note=x[3] or "", addr=x[1][4] or x[1][2], lat=x[1][5][2], lng=x[1][5][3],
                               reactions=reacts, hearts=sum(1 for e in reacts if "❤" in e or "♥" in e)))
            return
        for y in x: walk(y)
walk(state)
seen = {}; [seen.setdefault((p["name"], p["lat"]), p) for p in places]
places = list(seen.values())
json.dump(places, open(sys.argv[2], "w"), ensure_ascii=False, indent=1)
print(len(places))
for p in sorted(places, key=lambda p: -p["hearts"]):
    print(p["hearts"], "".join(p["reactions"]), "|", p["name"], "|", p["note"], "|", round(p["lat"],4), round(p["lng"],4))
