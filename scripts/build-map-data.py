"""Build the School map's data files from NYC Open Data (all public).

Run from the repo root:  python3 scripts/build-map-data.py

Sources (data.cityofnewyork.us):
- School Quality Reports (dnpx-dfnc): which District 2 schools exist in the latest report year,
  and whether each is an elementary, middle, K-8 or 6-12 school. Only schools with an
  elementary or middle report are kept, since the CEC covers district schools through grade 8.
  High schools and charter schools are outside its scope.
- 2019-2020 School Locations (wg9x-4ke6): address, building and latitude/longitude.
- Demographic Snapshot 2017-18 to 2021-22 (c7ru-d68s): total enrollment in the newest year, 2021-22.
- School Districts (8ugf-3d8u) and Borough Boundaries (gthc-hcne): the outlines drawn on the map.

Writes data/schools.csv and data/map-shapes.json.
"""
import csv, json, math, re, urllib.parse, urllib.request
from collections import defaultdict

API = "https://data.cityofnewyork.us/resource/"


def get(path, **params):
    url = API + path + ("?" + urllib.parse.urlencode(params) if params else "")
    with urllib.request.urlopen(url, timeout=60) as r:
        return json.load(r)


# ---------- schools ----------
sqr = get("dnpx-dfnc.json", **{"$select": "dbn,school_name,school_type,school_year",
                                "$where": "starts_with(dbn,'02M')",
                                "$group": "dbn,school_name,school_type,school_year", "$limit": 5000})
latest = max(x["school_year"] for x in sqr)
types, names = defaultdict(set), {}
for x in sqr:
    if x["school_year"] == latest:
        types[x["dbn"]].add(x["school_type"])
        names[x["dbn"]] = x["school_name"]


def band(t):
    if "K-8" in t: return "K-8"
    if "Elementary" in t: return "Elementary"
    if "Middle" in t and "High School" in t: return "Grades 6-12"
    if "Middle" in t: return "Middle"
    return None


# The city's neighborhood tabulation areas, renamed to the names families use.
NEIGHBORHOOD = {
    "Hudson Yards-Chelsea-Flatiron-Union Square": "Chelsea & Flatiron",
    "Lenox Hill-Roosevelt Island": "Lenox Hill",
    "Battery Park City-Lower Manhattan": "Financial District & Battery Park City",
    "Clinton": "Hell's Kitchen",
    "West Village": "Greenwich Village",
    "Upper East Side-Carnegie Hill": "Upper East Side",
    "SoHo-TriBeCa-Civic Center-Little Italy": "SoHo & Tribeca",
    "Turtle Bay-East Midtown": "Turtle Bay & Midtown East",
    "Murray Hill-Kips Bay": "Murray Hill & Kips Bay",
}
loc = {x["system_code"]: x for x in get("wg9x-4ke6.json", **{"$where": "geographical_district_code='2'", "$limit": 1000})}
enroll_rows = get("c7ru-d68s.json", **{"$select": "dbn,year,total_enrollment", "$where": "starts_with(dbn,'02M')", "$limit": 5000})
enroll_year = max(x["year"] for x in enroll_rows)
enrollment = {x["dbn"]: int(x["total_enrollment"]) for x in enroll_rows if x["year"] == enroll_year}
GRADES = {"PK": "Pre-K", "0K": "K"}
rows = []
for dbn in sorted(types):
    b = band(types[dbn])
    if not b or dbn not in loc:
        continue
    l = loc[dbn]
    g = [x for x in l["grades_final_text"].split(",") if x not in ("SE",)]
    if b == "Grades 6-12":
        g = ["06", "07", "08", "09", "10", "11", "12"]
    label = lambda x: GRADES[x] if x in GRADES else str(int(x))
    num = re.search(r"\b(?:P\.S\.|I\.S\.|M\.S\.|J\.H\.S\.|PS|IS|MS)\s*/?\s*(?:I\.S\.\s*)?0*(\d+)", names[dbn])
    rows.append({
        "dbn": dbn, "name": names[dbn].strip(), "type": b,
        "number": num.group(1) if num else str(int(dbn[3:])),
        "grades": f"{label(g[0])}–{label(g[-1])}", "grade_count": len(g),
        "address": re.sub(r"\s+", " ", l["primary_address_line_1"].replace("\xa0", " ")).title(),
        "neighborhood": "Roosevelt Island" if "MAIN STREET" in l["primary_address_line_1"].upper() and l["nta_name"].endswith("Roosevelt Island")
                        else NEIGHBORHOOD.get(l.get("nta_name", ""), l.get("nta_name", "")),
        "enrollment": enrollment.get(dbn, ""),
        "building": l["primary_building_code"],
        "lat": round(float(l["latitude"]), 6), "lon": round(float(l["longitude"]), 6),
    })

with open("data/schools.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0]))
    w.writeheader(); w.writerows(rows)
print(f"{len(rows)} schools from the {latest}-{int(latest) % 100 + 1:02d} reports")
print(f"enrollment from {enroll_year} for {sum(1 for r in rows if r['enrollment'] != '')} of them")


# ---------- outlines ----------
def rdp(pts, eps):
    if len(pts) < 3: return pts
    (x1, y1), (x2, y2) = pts[0], pts[-1]
    dx, dy = x2 - x1, y2 - y1
    n = math.hypot(dx, dy) or 1e-12
    dmax, idx = 0, 0
    for i in range(1, len(pts) - 1):
        d = abs(dy * pts[i][0] - dx * pts[i][1] + x2 * y1 - y2 * x1) / n
        if d > dmax: dmax, idx = d, i
    if dmax > eps:
        return rdp(pts[:idx + 1], eps)[:-1] + rdp(pts[idx:], eps)
    return [pts[0], pts[-1]]


def area(r):
    return abs(sum(r[i][0] * r[i - 1][1] - r[i - 1][0] * r[i][1] for i in range(len(r)))) / 2


def rings(geo, min_area):
    out = []
    for poly in geo["features"][0]["geometry"]["coordinates"]:
        outer = poly[0]
        if area(outer) < min_area: continue
        # A ring starts and ends on the same point, so simplify it in two halves split at its farthest point.
        k = max(range(len(outer)), key=lambda i: (outer[i][0] - outer[0][0]) ** 2 + (outer[i][1] - outer[0][1]) ** 2)
        s = rdp(outer[:k + 1], 0.00015)[:-1] + rdp(outer[k:], 0.00015)
        if len(s) >= 4: out.append([[round(x, 5), round(y, 5)] for x, y in s])
    return out


def geojson(path, **params):
    url = API + path + "?" + urllib.parse.urlencode(params)
    with urllib.request.urlopen(url, timeout=60) as r:
        return json.load(r)


shapes = {
    "district": rings(geojson("8ugf-3d8u.geojson", schooldist="2"), 2e-6),
    "manhattan": rings(geojson("gthc-hcne.geojson", boroname="Manhattan"), 2e-6),
    "sources": {"schools": f"NYC DOE School Quality Reports {latest}-{int(latest) % 100 + 1:02d}; locations from 2019-2020 School Locations",
                "enrollment": f"NYC DOE Demographic Snapshot, {enroll_year}",
                "outlines": "NYC School Districts; Borough Boundaries"},
}
with open("data/map-shapes.json", "w") as f:
    json.dump(shapes, f, separators=(",", ":"))
print("outlines:", len(shapes["district"]), "district rings,", len(shapes["manhattan"]), "Manhattan rings")
