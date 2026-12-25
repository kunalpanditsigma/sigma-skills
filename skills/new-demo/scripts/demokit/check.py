"""Pre-publish lint (offline) and post-publish checks (compile + speed).

lint(spec) -> (errors, warnings). Errors break or visibly spoil a demo; warnings are house style.
Also runs on any saved spec:  python3 check.py path/to/spec.json
"""
import json, re, sys, time
import concurrent.futures as cf, xml.etree.ElementTree as ET

CHARTS = {"bar-chart", "line-chart", "combo-chart", "area-chart", "scatter-chart", "kpi-chart", "pivot-table", "donut-chart", "pie-chart", "waterfall-chart"}
DATA = CHARTS | {"table", "input-table"}
STR = re.compile(r'"(?:[^"\\]|\\.)*"'); REF = re.compile(r"\[([^\[\]]+)\]"); GEN = re.compile(r"\b(GENERATOR|UNIFORM|RANDOM|RANDSTR|NORMAL|SEQ[1248])\s*\(", re.I)
BROKEN = [(re.compile(r"\bNumberFormat\s*\("), "NumberFormat() fails; use demokit.say()"), (re.compile(r"\bLength\s*\("), "Length() does not exist; use Len()"),
          (re.compile(r"\bNull\s*\("), "Null() does not exist; use Null"), (re.compile(r"\bOr\s*\(\s*\["), "Or() does not exist; use the 'or' operator"),
          (re.compile(r'DateFormat\([^"]*"[^"]*%-'), "DateFormat() prints %-d literally; use %d or Text(Day())")]
MAX_PAGES = 5


def name_of(e):
    n = e.get("name"); return n.get("text") if isinstance(n, dict) else n


def col_name(c):
    if c.get("name"): return c["name"]
    m = REF.fullmatch((c.get("formula") or "").strip()); return m.group(1).split("/")[-1] if m else None


def walk(o):
    if isinstance(o, dict):
        yield o
        for v in o.values(): yield from walk(v)
    elif isinstance(o, list):
        for v in o: yield from walk(v)


def lint(spec):
    d = spec.get("document") or spec.get("contents") or spec; E = d["elements"]; err, warn = [], []
    by = {}
    for e in E:
        if e["id"] in by: err.append(f"{e['id']}: duplicate element id")
        by[e["id"]] = e
    pages = {p["id"]: p for p in d["pages"]}
    for i in set(pages) & set(by): err.append(f"{i}: used as both a page id and an element id")
    src = lambda e: by.get((e.get("source") or {}).get("elementId")) if (e.get("source") or {}).get("kind") == "table" else None

    # ---- layout: everything placed once, nothing overlapping
    root = ET.fromstring("<r>" + re.sub(r"^\s*<\?xml.*?\?>", "", d["layout"]) + "</r>"); placed = {}
    span = lambda s: tuple(int(x) for x in s.split("/"))
    for node in root.iter():
        if node.tag == "Page" and node.get("id") in pages: 
            for x in node.iter():
                if x.get("elementId"): placed.setdefault(x.get("elementId"), node.get("id"))
        cells = [(x.get("elementId"), span(x.get("gridColumn")), span(x.get("gridRow"))) for x in node if x.get("gridColumn") and x.get("gridRow")]
        m = re.search(r"repeat\((\d+)", node.get("gridTemplateColumns") or "")
        for i, (a, c, r) in enumerate(cells):
            if m and c[1] > int(m.group(1)) + 1: err.append(f"{a}: runs past the right edge of its grid")
            for b, c2, r2 in cells[i + 1:]:
                if c[0] < c2[1] and c2[0] < c[1] and r[0] < r2[1] and r2[0] < r[1]: err.append(f"{a} overlaps {b}")
    allids = [x.get("elementId") for x in root.iter() if x.get("elementId")]
    for i in by.keys() - set(allids): err.append(f"{i}: not placed in the layout")
    for i in set(allids) - by.keys(): err.append(f"{i}: in the layout but not defined")
    for i in {x for x in allids if allids.count(x) > 1}: err.append(f"{i}: placed more than once")

    # ---- formulas resolve
    tables = {}
    for e in E:
        if e["kind"] in DATA and name_of(e):
            names = {col_name(c) for c in e.get("columns", [])} - {None}
            if (e.get("source") or {}).get("kind") == "linked":              # keys point at the parent's column ids
                p = {c["id"]: col_name(c) for c in by.get(e["source"].get("from"), {}).get("columns", [])}
                names |= {p.get(c.get("key")) for c in e["columns"]} - {None}
            tables.setdefault(name_of(e), set()).update(names)
    controls = {e.get("controlId") for e in E if e["kind"] == "control"}
    first_other = next((i for i, e in enumerate(E) if e["kind"] != "control"), len(E))
    if any(e["kind"] == "control" for e in E[first_other:]): err.append("controls must come before other elements (formulas that read them fail at query time)")

    def refs(e, text, where, own):
        err.extend(f"{e['id']}: {where}: {why}" for rx, why in BROKEN if rx.search(text if "DateFormat" in why else STR.sub('""', text)))
        text = STR.sub('""', text)
        for r in REF.findall(text):
            if "/" in r:
                t, c = r.split("/", 1)
                if t == "Custom SQL": 
                    st = e["source"].get("statement", "")
                    if c.lower() not in st.lower() and not re.search(r"select\s+([\w.]+\.)?\*", st, re.I): err.append(f"{e['id']}: {where} reads {c}, which its SQL does not return")
                elif t in tables:
                    if c not in tables[t]: err.append(f"{e['id']}: {where} reads [{r}], but '{t}' has no column '{c}'")
                elif (e.get("source") or {}).get("kind") in ("table", "sql", "linked", "empty") or e["kind"] == "text": err.append(f"{e['id']}: {where} reads [{r}], but there is no table named '{t}'")
            elif own is not None and r not in own and r not in controls: err.append(f"{e['id']}: {where} reads [{r}], which is not a column or control")
    for e in E:
        if e["kind"] in DATA:
            own = tables.get(name_of(e), set()) | {col_name(c) for c in e.get("columns", [])}
            for c in e.get("columns", []):
                if c.get("formula"): refs(e, c["formula"], f"column '{col_name(c) or c['id']}'", own)
                if "/" in (c.get("name") or ""): (warn if e["kind"] in CHARTS else err).append(f"{e['id']}: '/' in column name '{c['name']}' breaks references (use 'per')")
            if e["kind"] in ("table", "input-table") and "/" in (name_of(e) or ""): err.append(f"{e['id']}: '/' in table name breaks references")
            sid = (e.get("source") or {}).get("elementId")
            if sid and sid not in by: err.append(f"{e['id']}: its source {sid} does not exist")
        elif e["kind"] == "text":
            for m in re.findall(r"\{\{(.+?)\}\}", e.get("body", ""), re.S): refs(e, m, "text", None)

    # ---- controls
    def upstream(e):
        seen = []
        while e and e["id"] not in seen: seen.append(e["id"]); e = src(e)
        return seen
    for e in E:
        if e["kind"] != "control": continue
        if e.get("controlType") == "list" and e.get("nullValues") != "hidden": err.append(f"{e['id']}: list control shows a 'null' option (set nullValues: hidden)")
        s = (e.get("source") or {}).get("source") or {}; ups = upstream(by.get(s.get("elementId")))
        for f in e.get("filters") or []:
            t = f.get("source", {}).get("elementId")
            if t not in by: err.append(f"{e['id']}: filters {t}, which does not exist"); continue
            if f["columnId"] not in {c["id"] for c in by[t].get("columns", [])}: err.append(f"{e['id']}: filters a column {t} does not have ({f['columnId']})")
            if t in ups: warn.append(f"{e['id']}: filters {t}, which its own value list depends on (circular)")

    # ---- house style
    for e in E:
        k = e["kind"]
        if k == "tabbed-container" and (e.get("tabBar") or {}).get("alignment") != "justify": err.append(f"{e['id']}: tabs are not stretched (tabBar.alignment: justify)")
        if k == "form" and any(((e.get("header") or {}).get(x) or {}).get("visibility") != "hidden" for x in ("title", "description")): err.append(f"{e['id']}: form title or description is visible")
        if k == "input-table" and pages.get(placed.get(e["id"]), {}).get("visibility") != "hidden":
            if not (isinstance(e.get("name"), dict) and e["name"].get("visibility") == "hidden") or (e.get("tableComponents") or {}).get("summaryBar") != "hidden": warn.append(f"{e['id']}: input table shows its title or summary bar")
            if not e.get("sort"): warn.append(f"{e['id']}: input table is not sorted")
        s = src(e)
        if k in CHARTS and s and not s.get("groupings"):
            have = {c.get("formula") for c in e["columns"]}; sn = name_of(s)
            miss = [n for n in (col_name(c) for c in s["columns"] if not c.get("hidden")) if n and f"[{sn}/{n}]" not in have]
            if miss: warn.append(f"{e['id']}: drill-down is missing {len(miss)} source columns ({', '.join(miss[:3])}…)")
        st = (e.get("source") or {}).get("statement", "")
        if GEN.search(st): warn.append(f"{e['id']}: generates its data on every query. Freeze it")
        elif len(st) > 950_000: err.append(f"{e['id']}: SQL is over 950 KB")
        for o in walk(e.get("actions") or []):
            if o.get("effect") == "if-else":
                if "elseIf" in o: err.append(f"{e['id']}: elseIf is silently dropped; chain separate if-else steps")
                if any(x is not o and x.get("effect") == "if-else" for x in walk(o)): err.append(f"{e['id']}: nested if-else is rejected")
    for x in root.iter("Element"):
        e = by.get(x.get("elementId")); 
        if not e or not x.get("gridRow"): continue
        r = span(x.get("gridRow")); h = r[1] - r[0]
        if e["kind"] == "kpi-chart" and e.get("comparison") and h < 5: warn.append(f"{e['id']}: KPI with a comparison is {h} rows tall and may clip (use 5 or more)")
        if e["kind"] == "navigation" and (e.get("optionStyle") or {}).get("orientation") == "vertical":
            need = 2.5 * sum(p.get("visibility") != "hidden" for p in pages.values())
            if h < need: warn.append(f"{e['id']}: sidebar nav is {h} rows for {need:.0f} needed and will scroll")
    vis = [p for p in d["pages"] if p.get("visibility") != "hidden"]
    if len(vis) > MAX_PAGES: warn.append(f"{len(vis)} visible pages. Pages beyond {MAX_PAGES} have usually been removed later")
    n = sum(e["kind"] == "control" for e in E)
    if n > 300: err.append(f"{n} controls: specs near 450 time out on publish")
    return sorted(set(err)), sorted(set(warn))


BAD = re.compile(r"'([^']{0,200}(?:Unknown column|Dependency not found|Circular|expected type|Unknown function|Invalid (?:argument|formula|reference|column)|does not exist)[^']{0,200})'\s*::", re.I)


def compile_check(sigma, wid, elements):
    """Compile every data element without a warehouse read. Returns {element id: problem}."""
    todo = [e["id"] for e in elements if e["kind"] in DATA]

    def run(i):
        code, raw = sigma.raw("GET", f"/v2/workbooks/{wid}/elements/{i}/query", timeout=120); t = raw.decode(errors="replace")
        if code >= 300 or '"error"' in t[:400]: return i, t[:400]
        m = BAD.findall(t); return i, "; ".join(sorted(set(m)))[:400] if m else None
    with cf.ThreadPoolExecutor(8) as ex: return {i: p for i, p in ex.map(run, todo) if p}, len(todo)


def speed_check(sigma, wid, spec, limit=10.0):
    """Time a real query for every chart, KPI and table on visible pages. Anything slow is re-timed alone before it is reported."""
    d = spec["document"]; root = ET.fromstring("<r>" + d["layout"].split("?>", 1)[1] + "</r>"); vis = {p["id"] for p in d["pages"] if p.get("visibility") != "hidden"}
    ids = {x.get("elementId") for p in root.iter("Page") if p.get("id") in vis for x in p.iter() if x.get("elementId")}
    todo = [e["id"] for e in d["elements"] if e["id"] in ids and e["kind"] in DATA]; logs = {e["id"] for e in d["elements"] if e["kind"] == "input-table"}   # may be empty

    def run(i):
        t = time.time()
        try: rows = sigma.csv(wid, i, 5, 120); return i, time.time() - t, None if len(rows) > 1 or i in logs else "returned no rows"
        except Exception as e: return i, time.time() - t, str(e)[:300]
    with cf.ThreadPoolExecutor(6) as ex: res = list(ex.map(run, todo))
    out = []
    for i, s, p in sorted(res, key=lambda r: -r[1]):
        if not p and s > limit: i, s, p = run(i)
        out.append((i, round(s, 1), p or (f"slow: over {limit:.0f}s" if s > limit else None)))
    return sorted(out, key=lambda r: -r[1])


if __name__ == "__main__":
    bad = 0
    for p in sys.argv[1:]:
        with open(p) as f: er, wa = lint(json.load(f))
        print(f"{p}: {len(er)} errors, {len(wa)} warnings"); bad += len(er)
        for x in er: print("  ERROR", x)
        for x in wa: print("  warn ", x)
    sys.exit(1 if bad else 0)
