"""Building blocks for a Sigma demo workbook, with the house rules as defaults.

Applied automatically: drill-down columns on every element, hidden nulls on list controls, stretched tabs, a sidebar that
never scrolls, hidden form headers, calm card styling, a tabbed Data page, frozen data, controls ordered first, no overlaps.
See templates/build.py for a complete example.
"""
import argparse, base64, colorsys, json, math, mimetypes, os, re, sys
from .api import ApiError, LiveChanged, Sigma
from .check import CHARTS, col_name, compile_check, lint, name_of, speed_check
from .snapshot import Snapshots

num = lambda f: {"kind": "number", "formatString": f}
day = lambda f: {"kind": "datetime", "formatString": f}
class F:
    INT, NUM1, NUM2, PCT, PCT1 = num(",d"), num(",.1f"), num(",.2f"), num(".0%"), num(".1%")
    USD, USDK, USD2 = num("$,.0f"), num("$,.3~s"), num("$,.2f")
    DATE, MONTH, STAMP = day("%b %-d, %Y"), day("%b %y"), day("%b %-d, %-I:%M %p")
WHITE = "#FFFFFF"


def say(f, fmt=None):
    """Number formula -> text formula, for sentences and callouts. Sigma has no working NumberFormat(), so this builds the string.
    F.USDK gives $1.8M / $412K, F.USD $412,000, F.INT 1,234, F.PCT 18%, F.PCT1 18.4%, F.NUM1 7.3"""
    s = (fmt or F.INT)["formatString"]; pre = "$" if "$" in s else ""; a = f"Abs({f})"; sign = f'If({f} < 0, "-", "") & "{pre}" & '
    whole = lambda x: f"Text(Int(Round({x}, 0)))"
    one = lambda x: f'Text(Int(Round({x} * 10, 0) / 10)) & "." & Text(Mod(Int(Round({x} * 10, 0)), 10))'
    three = lambda x: f'Right("000" & Text(Mod(Int({x}), 1000)), 3)'
    if "%" in s: return "(" + sign + (one if ".1" in s else whole)(f"({a} * 100)") + ' & "%")'
    if "~s" in s: return "(" + sign + f'If({a} >= 999500, {one(f"({a} / 1000000)")} & "M", {a} >= 1000, {whole(f"({a} / 1000)")} & "K", {whole(a)}))'
    if ".1f" in s: return "(" + sign + one(a) + ")"
    n = f"Round({a}, 0)"
    return "(" + sign + f'If({n} >= 1000000, Text(Int({n} / 1000000)) & "," & {three(f"{n} / 1000")} & "," & {three(n)}, {n} >= 1000, Text(Int({n} / 1000)) & "," & {three(n)}, Text(Int({n}))))'


def mix(a, b, t):
    p = lambda h: [int(h[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02X%02X%02X" % tuple(round(x + (y - x) * t) for x, y in zip(p(a), p(b)))


def calm(h, sat=0.5):
    """Desaturate a brand colour for large fills; exact brand hex stays on the logo and small accents."""
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)); hh, l, s = colorsys.rgb_to_hls(r, g, b)
    return "#%02X%02X%02X" % tuple(round(c * 255) for c in colorsys.hls_to_rgb(hh, min(max(l, .26), .52), min(s, sat)))


class Brand:
    def __init__(self, primary, accent, logo=None, font="Inter", ink="#1F2733", canvas=None):
        self.primary, self.accent, self.logo, self.font, self.ink = primary.upper(), accent.upper(), logo, font, ink
        self.fill, self.fill2 = calm(primary), calm(accent, .6)
        self.tint, self.tint2, self.canvas = mix(self.fill, WHITE, .92), mix(self.fill2, WHITE, .86), canvas or mix(self.fill, WHITE, .96)
        self.slate, self.muted, self.border = "#55606E", "#8A93A0", mix(self.fill, "#ECEEF1", .88)
        self.good, self.bad, self.warn = "#3F8A66", "#C2563F", "#C4922E"
        self.scheme = [self.fill, self.fill2, "#6FA8A0", "#D6B25E", "#8C80B0", "#9DB7CE", "#C08A78", "#A9AFB8"]
        self.chips = {"good": ("#EAF4EE", "#2F6E50"), "warn": ("#FBF2DC", "#8A651A"), "bad": ("#FAEAE6", "#A2432B"), "info": (self.tint, self.fill), "off": ("#EFF1F3", self.slate)}
        self.card = {"backgroundColor": WHITE, "borderColor": self.border, "borderWidth": 1, "borderRadius": "round"}


def grid(tag, attrs, cols, body): return f'<{tag} {attrs} type="grid" gridTemplateColumns="repeat({cols}, 1fr)" gridTemplateRows="auto">\n{body}</{tag}>\n'
def at(eid, c, r): return f'<Element elementId="{eid}" gridColumn="{c[0]} / {c[1]}" gridRow="{r[0]} / {r[1]}"/>\n'
def const(v): return {"type": "constant", "value": {"type": "text", "value": v}}
def fx(f): return {"type": "formula", "formula": f}
def ctl(c): return {"type": "control", "control": c}
def column(c): return {"type": "column", "columnId": c}
def field(f): return {"type": "form-field", "fieldId": f}
def set_control(c, v): return {"effect": "set-control-value", "control": c, "value": v}
def open_(o): return {"effect": "open-overlay", "overlayId": o}
def when(cond, then): return {"effect": "if-else", "if": {"condition": fx(cond), "effects": then}}
CLOSE = {"effect": "close-overlay"}


class Page:
    """Top-to-bottom layout on 24 columns: each call adds the next full-width band, so elements cannot overlap."""
    def __init__(self, kit, pid, name, title, sub, actions=()):
        self.k, self.id, self.name, self.y, self.xml, self.controls = kit, pid, name, 1, "", []
        t = f"{pid}-ttl"; kit.text(t, kit.sp(title, 20, bold=True) + "\n\n" + kit.sp(sub, 12, kit.b.slate)); end = 25 - 4 * len(actions)
        self.xml += at(t, (1, end), (1, 4)) + "".join(at(a, (end + 4 * i, end + 4 * i + 4), (1, 3)) for i, a in enumerate(actions)); self.y = 4

    def _cuts(self, items):
        items = [i if isinstance(i, tuple) else (i, None) for i in items]; free = 24 - sum(w or 0 for _, w in items); n = sum(w is None for _, w in items)
        assert free >= 0 and (n == 0 or free >= n), f"{self.id}: row is wider than 24 columns"
        x, k = 1, 0
        for e, w in items:
            if w is None: w = free * (k + 1) // n - free * k // n; k += 1
            yield e, (x, x + w); x += w

    def row(self, height, *items):
        """Place elements side by side: page.row(14, 'chart-a', ('chart-b', 8)). A number is a width out of 24."""
        for e, c in self._cuts(items): self.xml += self.k.wrap.get(e, at)(e, c, (self.y, self.y + height))
        self.y += height; return self

    def filters(self, *items):
        """Controls that filter every chart and table on this page that carries the control's column."""
        self.controls += [i[0] if isinstance(i, tuple) else i for i in items]; return self.row(2, *items)

    def kpis(self, *ids): return self.row(6 if any("comparison" in self.k.el(i + "-k") for i in ids) else 5, *ids)

    def callout(self, eid, label, formula, height=3):
        """A live sentence. `formula` is a Sigma text formula, e.g. '"Margin fell to " & ' + say(k.agg("ord", "Sum([Margin]) / Sum([Revenue])"), F.PCT1)."""
        k = self.k; k.text(eid + "-t", k.sp(label.upper(), 10, k.b.fill, True) + "\n\n" + k.sp("{{" + formula + "}}", 13)); k.box(eid, eid + "-t", height, k.b.tint)
        return self.row(height, eid)


class Kit:
    def __init__(self, name, brand, build_dir=".", app=None, tagline="", roll="month"):
        self.name, self.b, self.dir, self.app, self.tagline = name, brand, os.path.abspath(build_dir), app or name, tagline
        self.sigma = Sigma(self.dir); self.snap = Snapshots(self.dir, roll)
        self.E, self.pages, self.data, self.sql, self.wrap, self.overlays, self.oxml, self.agents, self.state, self.about, self.buttons, self.links = [], [], [], {}, {}, [], "", [], [], [], [], []

    # ---- basics
    def add(self, e): self.E.append(e); return e["id"]
    def el(self, i): return next(e for e in self.E if e["id"] == i)
    def ref(self, eid, c): return f"[{name_of(self.el(eid))}/{c}]"
    def cid(self, eid, c): return next(x["id"] for x in self.el(eid)["columns"] if col_name(x) == c)
    def sp(self, t, size=13, color=None, bold=False):
        s = f'<span style="font-size: {size}px; color: {color or self.b.ink}">{t}</span>'; return f"**{s}**" if bold else s
    def text(self, eid, body, valign="center"): return self.add({"id": eid, "kind": "text", "body": body, "verticalAlign": valign})
    def title(self, t): return {"text": t, "fontWeight": "bold", "fontSize": 14, "color": self.b.ink}

    def box(self, eid, inner, rows, bg=WHITE):
        """Put one element inside a card."""
        self.add({"id": eid, "kind": "container", "style": dict(self.b.card, backgroundColor=bg)})
        self.wrap[eid] = lambda e, c, r: grid("Container", f'elementId="{e}" gridColumn="{c[0]} / {c[1]}" gridRow="{r[0]} / {r[1]}"', 12, at(inner, (1, 13), (1, r[1] - r[0])))
        return eid

    def button(self, eid, label, effects, filled=True):
        e = {"id": eid, "kind": "button", "text": label, "appearance": "filled" if filled else "outline", "borderRadius": "round", "actions": [{"id": "a-" + eid, "trigger": "on-click", "effects": effects}]}
        if filled: e.update(fillColor=self.b.fill, fontColor=WHITE)
        return self.add(e)

    # ---- data
    def source(self, eid, name, sql, cols, tab="Sources", note="", live=False, extra=()):
        """A SQL source. cols = [(SQL_COLUMN, "Display name", format or None), ...]. Frozen by default; live=True for real warehouse tables."""
        cs = [dict({"id": f"{eid}-{c[0].lower()}", "formula": f"[Custom SQL/{c[0]}]", "name": c[1]}, **({"format": c[2]} if len(c) > 2 and c[2] else {})) for c in cols]
        cs += [self._col(eid, i, x) for i, x in enumerate(extra)]
        self.sql[eid] = (sql, [c[0] for c in cols], live); self.data.append((eid, tab, note))
        return self.add({"id": eid, "kind": "table", "name": name, "source": {"kind": "sql", "connectionId": self.sigma.conn, "statement": sql}, "columns": cs, "order": [c["id"] for c in cs]})

    def _col(self, eid, i, x):
        """(name, formula[, format])"""
        return dict({"id": f"{eid}-c{i}", "name": x[0], "formula": x[1]}, **({"format": x[2]} if len(x) > 2 and x[2] else {}))

    def _copy(self, eid, parent, names=None):
        p = self.el(parent); out = []
        for i, c in enumerate(p["columns"]):
            n = col_name(c)
            if names is not None and n not in names: continue
            out.append(dict({"id": f"{eid}-p{i}", "name": n, "formula": f"[{name_of(p)}/{n}]"}, **({"format": c["format"]} if c.get("format") else {})))
        return sorted(out, key=lambda c: names.index(c["name"])) if names is not None else out

    def derive(self, eid, name, parent, extra=(), only=None, tab="Modelled", note=""):
        """A table built on another table: all its columns plus calculated ones. only = {"Column": [values]} filters the rows."""
        cs = self._copy(eid, parent) + [self._col(eid, i, x) for i, x in enumerate(extra)]
        e = {"id": eid, "kind": "table", "name": name, "source": {"kind": "table", "elementId": parent}, "columns": cs, "order": [c["id"] for c in cs]}
        if only: e["filters"] = self._only(eid, cs, only)
        self.data.append((eid, tab, note)); return self.add(e)

    def _only(self, eid, cs, only):
        out = []
        for i, (n, v) in enumerate(only.items()):
            hit = next(c["id"] for c in cs if col_name(c) == n); out.append({"id": f"{eid}-f{i}", "columnId": hit, "kind": "list", "mode": "include", "values": v})
        return out

    # ---- visuals. Values are formulas; write [Column] for a source column and it is qualified for you.
    def q(self, src, f):
        t = name_of(self.el(src)); names = {col_name(c) for c in self.el(src)["columns"]}
        return "".join(p if p.startswith('"') else re.sub(r"\[([^\[\]/]+)\]", lambda m: f"[{t}/{m[1]}]" if m[1] in names else m[0], p) for p in re.split(r'("(?:[^"\\]|\\.)*")', f))

    agg = q                             # k.agg("ord", "Sum([Revenue])") -> a formula usable in text and callouts

    def kpi(self, eid, src, label, value, fmt=F.INT, prior=None, prior_label="prior", good_up=True, size=24):
        i = eid + "-k"; cs = [{"id": i + "-v", "name": label, "formula": self.q(src, value), "format": fmt}]
        e = {"id": i, "kind": "kpi-chart", "source": {"kind": "table", "elementId": src}, "columns": cs, "value": {"columnId": i + "-v", "color": self.b.ink, "fontSize": size},
             "name": {"text": label, "color": self.b.slate, "fontWeight": "bold", "fontSize": 11}, "style": {"backgroundColor": "transparent"}}
        if prior:
            cs.append({"id": i + "-p", "name": prior_label, "formula": self.q(src, prior), "format": fmt}); g, r = self.b.good, self.b.bad
            e.update(comparisonColumn={"columnId": i + "-p"}, comparison={"display": "delta", "colorGood": g if good_up else r, "colorBad": r if good_up else g})
        self.add(e); return self.box(eid, i, 6)

    def _chart(self, eid, kind, src, title, x, ys, by, only, **kw):
        """x = (label, formula[, format]); ys = [(label, formula[, format[, 'bar'|'line']])]"""
        c = lambda s, t: dict({"id": f"{eid}-{s}", "name": t[0], "formula": self.q(src, t[1])}, **({"format": t[2]} if len(t) > 2 and t[2] else {}))
        cs = [c("x", x)] + [c(f"y{i}", y) for i, y in enumerate(ys)]; ids = [f"{eid}-y{i}" for i in range(len(ys))]
        e = {"id": eid, "kind": kind, "source": {"kind": "table", "elementId": src}, "columns": cs, "xAxis": {"columnId": f"{eid}-x"}, "yAxis": {"columnIds": ids},
             "name": self.title(title), "style": dict(self.b.card), "legend": {"visibility": "visible" if by or len(ys) > 1 else "hidden"}}
        if by: cs.append(c("by", by)); e["color"] = {"by": "category", "column": f"{eid}-by", "scheme": self.b.scheme}
        elif len(ys) == 1: e["color"] = {"by": "single", "value": self.b.fill}
        if only:
            cs += [{"id": f"{eid}-o{i}", "name": n, "formula": self.q(src, f"[{n}]")} for i, n in enumerate(only) if not any(z["name"] == n for z in cs)]; e["filters"] = self._only(eid, cs, only)
        e.update(kw); return self.add(e)

    def bars(self, eid, src, title, x, ys, by=None, only=None, sort="value", labels=True, stacking=None):
        """Horizontal bars, largest first (sort=None keeps the category order)."""
        self._chart(eid, "bar-chart", src, title, x, ys, by, only, orientation="horizontal", dataLabel={"labels": "shown" if labels else "hidden"}, stacking=stacking or ("stacked" if by else "none"))
        if sort: self.el(eid)["xAxis"]["sort"] = {"by": f"{eid}-y0", "direction": "descending"}
        return eid

    def columns(self, eid, src, title, x, ys, by=None, only=None, labels=False, stacking=None):
        """Vertical bars, for time on the x axis."""
        self._chart(eid, "bar-chart", src, title, x, ys, by, only, dataLabel={"labels": "shown" if labels else "hidden"}, stacking=stacking or ("stacked" if by else "none"))
        self.el(eid)["xAxis"]["format"] = {"labels": {"labelAngle": 0}}; return eid

    def line(self, eid, src, title, x, ys, by=None, only=None):
        self._chart(eid, "line-chart", src, title, x, ys, by, only); self.el(eid)["xAxis"]["format"] = {"labels": {"labelAngle": 0}}; return eid

    def combo(self, eid, src, title, x, ys, only=None):
        self._chart(eid, "combo-chart", src, title, x, ys, None, only); e = self.el(eid); e.pop("color", None)
        e["yAxis"] = {"columnIds": [{"columnId": f"{eid}-y{i}", "type": y[3] if len(y) > 3 else "bar"} for i, y in enumerate(ys)]}
        e["xAxis"]["format"] = {"labels": {"labelAngle": 0}}; return eid

    def pivot(self, eid, src, title, rows, columns, values, only=None):
        c = lambda s, t: dict({"id": f"{eid}-{s}", "name": t[0], "formula": self.q(src, t[1])}, **({"format": t[2]} if len(t) > 2 and t[2] else {}))
        R, C, V = [[c(f"{s}{i}", t) for i, t in enumerate(g)] for s, g in (("r", rows), ("c", columns), ("v", values))]; cs = R + C + V
        e = {"id": eid, "kind": "pivot-table", "name": self.title(title), "source": {"kind": "table", "elementId": src}, "style": dict(self.b.card), "columns": cs,
             "rowsBy": [{"columnId": x["id"]} for x in R], "columnsBy": [{"columnId": x["id"]} for x in C], "values": [x["id"] for x in V]}
        if only: cs += [{"id": f"{eid}-o{i}", "name": n, "formula": self.q(src, f"[{n}]")} for i, n in enumerate(only)]; e["filters"] = self._only(eid, cs, only)
        return self.add(e)

    FACE = {"preset": "presentation", "cellSpacing": "medium"}
    def _face(self): return dict(self.FACE, textStyles={"header": {"backgroundColor": WHITE, "fontSize": 11, "color": self.b.muted}, "cell": {"backgroundColor": WHITE, "fontSize": 12}})

    def table(self, eid, src, title, show, sort=None, desc=True, chips=None, on_select=None, widths=None):
        """A list view of the `show` columns; the rest are added hidden. chips = {"Status": {"Late": "bad", "On track": "good"}}"""
        cs = self._copy(eid, src, show)
        for c in cs:
            if widths and c["name"] in widths: c["style"] = {"width": widths[c["name"]]}
        e = {"id": eid, "kind": "table", "name": self.title(title), "source": {"kind": "table", "elementId": src}, "columns": cs, "order": [c["id"] for c in cs],
             "style": dict(self.b.card), "tableComponents": {"summaryBar": "hidden"}, "tableStyle": self._face()}
        cid = lambda n: next(c["id"] for c in cs if c["name"] == n)
        if sort: e["sort"] = [{"columnId": cid(sort), "direction": "descending" if desc else "ascending"}]
        for n, m in (chips or {}).items():
            e.setdefault("conditionalFormats", []).extend({"type": "single", "columnIds": [cid(n)], "condition": "formula", "formula": f'[{n}] = "{v}"',
                                                           "style": {"backgroundColor": self.b.chips[s][0], "color": self.b.chips[s][1]}} for v, s in m.items())
        self.add(e)
        if on_select: e["actions"] = [{"id": "a-" + eid, "trigger": "on-select", "effects": on_select(cid)}]
        return eid

    # ---- controls
    def pick(self, eid, control_id, label, src, col, default=None):
        """A list filter over a source column. Multi-select, or single-select when `default` is given."""
        e = {"id": eid, "kind": "control", "controlId": control_id, "name": label, "controlType": "list", "selectionMode": "single" if default else "multiple", "mode": "include", "nullValues": "hidden",
             "source": {"kind": "source", "source": {"kind": "table", "elementId": src}, "columnId": self.cid(src, col)}, "filters": [], "_col": col}
        e.update({"value": default} if default else {"values": []}); return self.add(e)

    def switch(self, eid, control_id, label, values, default=None):
        """A segmented control for formulas to read as [control_id]. It filters nothing by itself."""
        return self.add({"id": eid, "kind": "control", "controlId": control_id, "name": label, "controlType": "segmented", "value": default or values[0], "source": {"kind": "manual", "valueType": "text", "values": values}})

    def hold(self, eid, control_id, label, value=None, hidden=True):
        """A text control. Hidden ones carry the clicked row and sit on the Data page's Selection state tab."""
        e = {"id": eid, "kind": "control", "controlId": control_id, "name": label, "controlType": "text", "mode": "equals", "case": "insensitive", "includeNulls": "when-no-value-is-selected", "showOperators": False}
        if value is not None: e["value"] = value
        if hidden: self.state.append(eid)
        return self.add(e)

    # ---- overlays
    def _overlay(self, oid, xml, cols): self.oxml += grid("Page", f'id="{oid}"', cols, xml)
    def message(self, oid, title, body):
        self.text(oid + "-t", self.sp(body))
        self.overlays.append({"id": oid, "type": "modal", "name": title, "modal": {"width": "small", "header": {"title": title, "showCloseIcon": "shown"},
                              "footer": {"primaryCta": {"visible": "hidden"}, "secondaryCta": {"visible": "hidden"}}}}); self._overlay(oid, at(oid + "-t", (1, 13), (1, 5)), 12)
    def drawer(self, oid, title, xml, cols=12, width="large"):
        self.overlays.append({"id": oid, "type": "drawer", "name": title, "drawer": {"width": width, "header": {"title": title, "showTitle": "shown", "showCloseIcon": "shown"}, "showShadow": "shown"}}); self._overlay(oid, xml, cols)

    # ---- write-back
    def approvals(self, pfx, src, key, title, details, seed=None, item="request", pending="Pending", approve="Approved", reject="Sent back"):
        """Approval write-back. Click a row -> drawer with its details and a note -> Approve / Send back -> an append-only log in the warehouse.

        src: table with one row per item. key: unique text column. details: columns to show in the drawer. seed: column holding each item's starting status.
        Returns (status_table_id, log_card_id). The status table has every source column plus Status, Decided By and Decision Note; build KPIs and lists on it,
        and make the list clickable with on_select=kit.review(pfx).
        """
        P = pfx.title().replace("-", ""); log, st = f"{pfx}_log", f"{pfx}-st"; ln = f"{title} Log"; u = pfx.replace("-", "_"); self._ap = getattr(self, "_ap", {}); self._ap[pfx] = (P, key)
        self.add({"id": log, "kind": "input-table", "name": {"text": ln, "visibility": "hidden"}, "inputMode": "view", "source": {"kind": "empty", "connectionId": self.sigma.conn}, "columns": [
            {"id": f"{u}_key", "type": "text", "name": key}, {"id": f"{u}_dec", "type": "text", "name": "Decision"}, {"id": f"{u}_note", "type": "text", "name": "Note"},
            {"id": "CREATED_BY", "name": "Decided By"}, {"id": "CREATED_AT", "name": "Decided At", "format": F.STAMP},
            {"id": f"{u}-ev", "name": "Event", "hidden": True, "formula": 'DateFormat([Decided At], "%Y%m%d%H%M%S") & "|" & [Decision] & "|" & Coalesce([Decided By], "") & "|" & Coalesce([Note], "")'}],
            "tableComponents": {"summaryBar": "hidden"}, "tableStyle": self._face(), "sort": [{"columnId": "CREATED_AT", "direction": "descending"}], "style": {"backgroundColor": WHITE, "borderRadius": "round"}})
        ev = f"Rollup(Max([{ln}/Event]), [{key}], [{ln}/{key}])"; first = f"Coalesce([{seed}], \"{pending}\")" if seed else f'"{pending}"'
        self.derive(st, f"{title} Status", src, extra=[("Last Event", ev), ("Status", f'If(IsNull([Last Event]), {first}, SplitPart([Last Event], "|", 2))'),
                    ("Decided By", 'Coalesce(SplitPart([Last Event], "|", 3), "")'), ("Decision Note", 'Coalesce(SplitPart([Last Event], "|", 4), "")')], tab="Write-back", note=f"{title}: each {item} with its newest decision from the log.")
        self.hold(f"{pfx}-sk", f"{P}Key", f"{title}: selected"); self.hold(f"{pfx}-ss", f"{P}Status", f"{title}: selected status"); self.hold(f"{pfx}-sn", f"{P}Note", "Note (optional)", hidden=False)
        look = lambda c: f"Lookup([{name_of(self.el(src))}/{c}], [{P}Key], [{name_of(self.el(src))}/{key}])"
        def show(c):
            kind = next(x for x in self.el(src)["columns"] if col_name(x) == c).get("format") or {}; f = kind.get("formatString", "")
            return f'DateFormat({look(c)}, "%b %d, %Y")' if kind.get("kind") == "datetime" else say(look(c), kind) if f else f"Text({look(c)})"
        self.text(f"{pfx}-dh", self.sp("{{[" + P + "Key]}}", 20, bold=True) + "\n\n" + self.sp("{{\"Status: \" & [" + P + "Status]}}", 12, self.b.slate)); xml = at(f"{pfx}-dh", (1, 13), (1, 4)); y = 4
        for i, c in enumerate(details):
            self.text(f"{pfx}-d{i}t", self.sp(c.upper(), 10, self.b.muted, True) + "\n\n" + self.sp("{{" + show(c) + "}}", 15, bold=True)); self.box(f"{pfx}-d{i}", f"{pfx}-d{i}t", 4, self.b.tint); x = 1 + 6 * (i % 2)
            xml += self.wrap[f"{pfx}-d{i}"](f"{pfx}-d{i}", (x, x + 6), (y, y + 4)); y += 4 if i % 2 or i == len(details) - 1 else 0
        done, again = f"{pfx}-mdone", f"{pfx}-magain"
        def decide(bid, label, decision, filled):
            return self.button(bid, label, [when(f'[{P}Status] != "{pending}"', [open_(again)]), when(f'[{P}Status] = "{pending}"', [
                {"effect": "insert-rows", "tableElementId": log, "values": {f"{u}_key": ctl(f"{P}Key"), f"{u}_dec": const(decision), f"{u}_note": ctl(f"{P}Note")}}, set_control(f"{P}Status", const(decision)), CLOSE, open_(done)])], filled)
        decide(f"{pfx}-no", "Send back" if reject == "Sent back" else reject, reject, False); decide(f"{pfx}-ok", "Approve" if approve == "Approved" else approve, approve, True)
        xml += at(f"{pfx}-sn", (1, 13), (y, y + 2)) + at(f"{pfx}-no", (1, 6), (y + 3, y + 5)) + at(f"{pfx}-ok", (6, 13), (y + 3, y + 5)); self.drawer(f"{pfx}-dr", f"Review {item}", xml)
        self.message(done, "Decision saved", f"Written to the warehouse with your name and the time. The {item}'s status is updated everywhere."); self.message(again, "Already decided", f"This {item} already has a decision, so nothing was changed.")
        self.text(f"{pfx}-lt", self.sp("Decision log", 14, bold=True) + "\n\n" + self.sp("Every decision, who made it and when. Stored in your warehouse.", 12, self.b.muted)); lc = f"{pfx}-lc"; self.add({"id": lc, "kind": "container", "style": dict(self.b.card)})
        self.wrap[lc] = lambda e, c, r: grid("Container", f'elementId="{e}" gridColumn="{c[0]} / {c[1]}" gridRow="{r[0]} / {r[1]}"', 24, at(f"{pfx}-lt", (1, 25), (1, 3)) + at(log, (1, 25), (3, r[1] - r[0])))
        return st, lc

    def review(self, pfx):
        """on_select for a table built on the approvals status table: remembers the row and opens the drawer."""
        P, key = self._ap[pfx]
        return lambda cid: [set_control(f"{P}Key", column(cid(key))), set_control(f"{P}Status", column(cid("Status"))), {"effect": "clear-control", "scope": {"type": "control", "controlId": f"{P}Note"}}, open_(f"{pfx}-dr")]

    # ---- shell
    def page(self, pid, name, title, sub, actions=()): p = Page(self, pid, name, title, sub, actions); self.pages.append(p); return p

    def agent(self, name, role, sources, questions, facts=""):
        """A read-only assistant in a drawer, opened from the header."""
        aid = "ag-ask"; ins = f"You are {name}, a read-only analyst. {role}\n{facts}\nRules:\n- Use only the data you are given and show the figures you used.\n- Never name tables, schemas, columns or data models; use plain business words.\n- You cannot change data. Say so if asked, and point to the right page.\n- Answer in one line, then up to four bullets."
        self.agents.append({"id": aid, "name": name, "instructions": ins, "greeting": {"mode": "static", "message": f"Hi, I'm {name}. I can read this app's data but not change it. Try:\n\n" + "\n".join(f"• *{x}*" for x in questions)},
                            "dataSources": [{"kind": "table", "elementId": s} for s in sources], "tools": []})
        self.add({"id": "ask-chat", "kind": "chat", "agentId": aid}); self.drawer("ask-dr", f"✦ {name}", at("ask-chat", (1, 25), (1, 36)), 24); self.buttons.append(self.button("hd-ask", f"✦ {name}", [open_("ask-dr")]))

    def link(self, label, url): self.links.append((label, url))

    def _shell(self):
        n = len(self.pages); y = 1; x = ""
        if self.b.logo:
            path = os.path.join(self.dir, self.b.logo); mime = mimetypes.guess_type(path)[0] or "image/png"
            with open(path, "rb") as f: uri = f"data:{mime};base64," + base64.b64encode(f.read()).decode()
            self.add({"id": "sb-logo", "kind": "image", "source": {"kind": "url", "url": uri}, "style": {"fit": "scale-down", "backgroundColor": "transparent"}}); x += at("sb-logo", (1, 6), (1, 4)); y = 4
        self.text("sb-name", self.sp(self.app, 16, bold=True) + "\n\n" + self.sp(self.tagline, 11, self.b.muted), "top"); x += at("sb-name", (1, 7), (y, y + 3)); y += 3
        self.add({"id": "sb-nav", "kind": "navigation", "mode": "auto", "optionStyle": {"style": "pill", "orientation": "vertical", "textColor": self.b.ink, "selectedColor": self.b.fill}}); h = math.ceil(2.5 * n) + 2; x += at("sb-nav", (1, 7), (y, y + h)); y += h
        for i, (lab, url) in enumerate(self.links):
            self.button(f"sb-l{i}", lab, [{"effect": "open-url", "openTarget": "_blank", "url": url}], False); x += at(f"sb-l{i}", (1, 7), (y, y + 2)); y += 2
        self.text("sb-about", "\n\n".join([self.sp("ABOUT THIS DATA", 10, self.b.fill, True)] + [self.sp(t, 11, self.b.slate) for t in self.about or ["Synthetic sample data for a Sigma demo"]]), "top"); x += at("sb-about", (1, 7), (y, y + 8))
        self.text("hd-t", self.sp(self.app, 15, bold=True)); m = len(self.buttons); hx = at("hd-t", (1, 25 - 5 * m), (1, 3)) + "".join(at(b, (25 - 5 * (m - i), 30 - 5 * (m - i)), (1, 3)) for i, b in enumerate(self.buttons)); ids = [p.id for p in self.pages]
        self.panels = [{"id": "panel-side", "title": "Navigation", "pages": ids, "type": "sidebar", "width": "medium", "config": {"backgroundColor": WHITE}}, {"id": "panel-head", "title": "Header", "pages": ids, "type": "header", "config": {"backgroundColor": WHITE}}]
        return grid("Panel", 'id="panel-side"', 6, x) + grid("Panel", 'id="panel-head"', 24, hx)

    def _data_page(self):
        tabs = {}
        for e, t, n in self.data: tabs.setdefault(t, []).append((e, n))
        self.text("dt-ttl", self.sp("Data · everything behind this app", 14, bold=True)); body, hmax = "", 6
        for t, items in tabs.items():
            y, b = 1, ""
            for e, n in items: self.text("dt-n-" + e, self.sp(f"{name_of(self.el(e))}. {n}", 12, self.b.slate)); b += at("dt-n-" + e, (1, 25), (y, y + 2)) + at(e, (1, 25), (y + 2, y + 15)); y += 15
            body += grid("Tab", "", 24, b); hmax = max(hmax, y)
        names = list(tabs)
        if self.state:
            self.text("dt-sel", self.sp("Set when a row is clicked; read by the drawers.", 12, self.b.slate)); names.append("Selection state")
            body += grid("Tab", "", 24, at("dt-sel", (1, 25), (1, 3)) + "".join(at(c, (1 + 6 * (i % 4), 7 + 6 * (i % 4)), (3 + 2 * (i // 4), 5 + 2 * (i // 4))) for i, c in enumerate(self.state)))
        self.add({"id": "dt-tabs", "kind": "tabbed-container", "tabs": [{"name": t} for t in names], "tabBar": {"alignment": "justify"}}); body = body.replace('<Tab  type="grid"', "<Tab")
        return grid("Page", 'id="pdata"', 24, at("dt-ttl", (1, 25), (1, 3)) + f'<TabbedContainer elementId="dt-tabs" type="tabbed-container" gridColumn="1 / 25" gridRow="3 / {4 + hmax}">\n{body}</TabbedContainer>\n')

    def _drill_down(self):
        for e in self.E:
            s = e.get("source") or {}
            if s.get("kind") != "table" or not (e["kind"] in CHARTS or e["kind"] == "table"): continue
            src = self.el(s["elementId"]); t = name_of(src); have = {c.get("formula") for c in e["columns"]}; names = {col_name(c) for c in e["columns"]}
            for i, c in enumerate(src["columns"]):
                f = f"[{t}/{col_name(c)}]"
                if c.get("hidden") or f in have: continue
                if e["kind"] in CHARTS: e["columns"].append({"id": f"{e['id']}-dx{i}", "formula": f})
                elif col_name(c) not in names: e["columns"].append({"id": f"{e['id']}-dx{i}", "name": col_name(c), "formula": f, "hidden": True})

    def _targets(self):
        for p in self.pages:
            on = set(re.findall(r'elementId="([^"]+)"', p.xml))
            for c in p.controls:
                e = self.el(c)
                if "_col" not in e: continue
                for t in (x for x in self.E if x["id"] in on and x["kind"] in CHARTS | {"table"}):
                    s = self.el(t["source"]["elementId"]); f = f"[{name_of(s)}/{e['_col']}]"; hit = next((x["id"] for x in t["columns"] if x.get("formula") == f), None)
                    if hit: e["filters"].append({"source": {"kind": "table", "elementId": t["id"]}, "columnId": hit})
                if not e["filters"]: raise ValueError(f"{c}: nothing on page '{p.name}' has the column '{e['_col']}'")

    def spec(self):
        if getattr(self, "_spec", None): return self._spec
        for i, (sql, _, live) in self.sql.items():
            d = None if live else self.snap.load(i, sql); self.el(i)["source"]["statement"] = self.snap.serve(d, i) if d else sql
        self._drill_down(); self._targets(); shell, data, b = self._shell(), self._data_page(), self.b
        for e in self.E:
            e.pop("_col", None)
            if e.get("filters") == []: e.pop("filters")
        self.E.sort(key=lambda e: e["kind"] != "control")
        self._spec = {"name": self.name, "folderId": self.sigma.folder, "document": {"kind": "workbook", "schemaVersion": 1,
            "pages": [{"id": p.id, "name": p.name} for p in self.pages] + [{"id": "pdata", "name": "Data", "visibility": "hidden"}], "elements": self.E,
            "layout": '<?xml version="1.0" encoding="utf-8"?>\n' + "".join(grid("Page", f'id="{p.id}"', 24, p.xml) for p in self.pages) + data + self.oxml + shell, "panels": self.panels, "overlays": self.overlays, "agents": self.agents,
            "settings": {"theme": {"name": "Light", "overrides": {"colors": {"text": b.ink, "highlight": b.fill, "success": b.good, "warning": b.warn, "danger": b.bad, "darkMode": "hidden"},
                "colorOverrides": [{"name": "baseCanvasSurface", "color": b.canvas}, {"name": "accentFill", "color": b.fill}], "categoricalScheme": b.scheme, "borderRadius": "round", "fonts": {"textFont": b.font, "dataFont": b.font},
                "pageWidth": "full", "tableStyles": {"preset": "presentation", "cellSpacing": "small"}}}, "navigation": {"pageHeader": "enabled", "pageSidebar": "enabled", "primary": "sidebar"}}}}
        return self._spec

    # ---- run
    def main(self):
        a = argparse.ArgumentParser(description="Freeze data, check, publish, then compile-check, time and screenshot the workbook.")
        a.add_argument("--lint", action="store_true", help="offline checks only"); a.add_argument("--dry", action="store_true", help="freeze, lint and API validation, without publishing")
        a.add_argument("--refreeze", action="store_true", help="regenerate all frozen data"); a.add_argument("--force", action="store_true", help="overwrite edits made in the Sigma UI"); a.add_argument("--quick", action="store_true", help="skip timing and screenshots")
        o = a.parse_args(); s = self.sigma
        if not o.lint:
            for k, n in self.snap.freeze_stale(s, [(i, q, c) for i, (q, c, live) in self.sql.items() if not live], o.refreeze).items(): print(f"froze {k}: {n:,} rows")
        spec = self.spec(); er, wa = lint(spec)
        for x in wa: print("warn ", x)
        for x in er: print("ERROR", x)
        print(f"lint: {len(er)} errors, {len(wa)} warnings, {len(spec['document']['elements'])} elements")
        if er: sys.exit(1)
        with open(os.path.join(self.dir, "workbook_spec.json"), "w") as f: json.dump(spec, f)
        if o.lint: return
        try:
            s.dry_run(spec); print("API validation: ok")
            if o.dry: return
            st = s.publish(spec, o.force)
        except (ApiError, LiveChanged) as e: sys.exit(f"STOPPED: {e}")
        wid = st["workbookId"]; print("published:", st["url"]); bad, n = compile_check(s, wid, spec["document"]["elements"]); print(f"compile: {n} elements, {len(bad)} failing")
        for k, v in bad.items(): print("ERROR", k, v)
        if bad: sys.exit(1)
        if o.quick: return
        t = speed_check(s, wid, spec); flagged = [r for r in t if r[2]]; print(f"speed: {len(t)} visible elements, slowest {t[0][1]}s ({t[0][0]})" if t else "speed: nothing to time")
        for i, sec, p in flagged: print("CHECK", i, f"{sec}s", p)
        shots = s.shots(wid, [p.id for p in self.pages], os.path.join(self.dir, "shots"))
        for p, v in shots.items(): print("shot", p, v)
        if flagged or any(v.startswith("FAIL") for v in shots.values()): sys.exit(2)
