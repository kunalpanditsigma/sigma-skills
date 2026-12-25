"""Freeze generated SQL once and serve it as a small inline table, so no dashboard query re-runs the generator.

roll: how frozen dates move as time passes, applied to every source in the demo alike
  "month"  shift by whole months (monthly or first-of-month data)      "week"  shift by whole weeks (daily data; keeps weekdays)
  None     dates stay exactly as frozen (use when on-screen text names specific months)
Snowflake only. Results over 10,000 rows or 900 KB should be loaded as a real table instead.
"""
import datetime as dt, hashlib, json, os, re
import concurrent.futures as cf

MAX_ROWS, MAX_BYTES = 10_000, 900_000
DATE = re.compile(r"\d{4}-\d{2}-\d{2}"); STAMP = re.compile(r"\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}(:\d{2})?(\.\d+)?( ?(Z|[+-]\d{2}:?\d{2}))?")
sha = lambda sql: hashlib.sha256(sql.encode()).hexdigest()[:16]


class Snapshots:
    def __init__(self, build_dir, roll="month"):
        assert roll in ("month", "week", None), roll
        self.dir, self.roll = os.path.join(build_dir, "frozen"), roll

    def path(self, k): return os.path.join(self.dir, k + ".json")

    def load(self, k, sql):
        """The frozen data if it matches this SQL, else None."""
        if not os.path.exists(self.path(k)): return None
        with open(self.path(k)) as f: d = json.load(f)
        return d if d["sha"] == sha(sql) else None

    def freeze(self, sigma, k, sql, cols):
        rows = sigma.sql(f"SELECT TO_JSON(OBJECT_CONSTRUCT_KEEP_NULL(*)) AS J FROM (\n{sql}\n)", ["J"], MAX_ROWS + 1, 600)[1:]
        if not rows: raise ValueError(f"{k}: the source returned no rows")
        if len(rows) > MAX_ROWS: raise ValueError(f"{k}: more than {MAX_ROWS:,} rows. Aggregate it, or load it as a table and pass live=True")
        recs = [json.loads(r[0]) for r in rows]; miss = [c for c in cols if c not in recs[0]]
        if miss: raise ValueError(f"{k}: the SQL does not return {miss}; it returns {sorted(recs[0])}")
        d = {"sha": sha(sql), "anchor": dt.date.today().isoformat(), "cols": cols, "rows": [[r.get(c) for c in cols] for r in recs]}
        self.serve(d, k)                                  # validate before saving
        os.makedirs(self.dir, exist_ok=True)
        with open(self.path(k), "w") as f: json.dump(d, f, separators=(",", ":"))
        return len(recs)

    def freeze_stale(self, sigma, sources, force=False):
        todo = [(k, s, c) for k, s, c in sources if force or not self.load(k, s)]
        with cf.ThreadPoolExecutor(4) as ex:
            fs = [(k, ex.submit(self.freeze, sigma, k, s, c)) for k, s, c in todo]
            return {k: f.result() for k, f in fs}

    def serve(self, d, k=""):
        """Inline-table SQL with the source's column names and types."""
        kinds = []
        for j, c in enumerate(d["cols"]):
            v = [r[j] for r in d["rows"] if r[j] is not None]
            if v and all(isinstance(x, bool) for x in v): kinds.append("BOOLEAN")
            elif v and all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in v): kinds.append("INT" if all(isinstance(x, int) for x in v) else "FLOAT")
            elif v and all(isinstance(x, str) and DATE.fullmatch(x) for x in v): kinds.append("DATE")
            elif v and all(isinstance(x, str) and STAMP.fullmatch(x) for x in v): kinds.append("TIMESTAMP_NTZ")
            else: kinds.append("TEXT")
            if self.roll == "month" and kinds[-1] in ("DATE", "TIMESTAMP_NTZ"):
                for x in v:
                    y = dt.date.fromisoformat(x[:10])
                    if y.day > 28 and (y + dt.timedelta(1)).day != 1:
                        raise ValueError(f"{k}.{c} has daily dates ({y}); rolling by month would pile days up. Use Kit(..., roll='week') or roll=None")

        def lit(x):
            if x is None: return "NULL"
            if isinstance(x, bool): return "TRUE" if x else "FALSE"
            if isinstance(x, (int, float)): return repr(x)
            if isinstance(x, (dict, list)): x = json.dumps(x)
            return "'" + str(x).replace("\\", "\\\\").replace("'", "''") + "'"

        def out(j, c, kd):
            e = f"c{j}::{kd}"
            if kd in ("DATE", "TIMESTAMP_NTZ") and self.roll == "month": e = f"ADD_MONTHS({e}, DATEDIFF('month', TO_DATE('{d['anchor']}'), CURRENT_DATE()))"
            if kd in ("DATE", "TIMESTAMP_NTZ") and self.roll == "week": e = f"DATEADD('day', 7 * FLOOR(DATEDIFF('day', TO_DATE('{d['anchor']}'), CURRENT_DATE()) / 7), {e})"
            return f"{e} AS {c}"
        sql = ("SELECT " + ", ".join(out(j, c, kd) for j, (c, kd) in enumerate(zip(d["cols"], kinds))) + "\nFROM VALUES\n"
               + ",\n".join("(" + ",".join(lit(x) for x in r) + ")" for r in d["rows"]) + f"\nAS t({', '.join(f'c{j}' for j in range(len(kinds)))})")
        if len(sql.encode()) > MAX_BYTES: raise ValueError(f"{k}: snapshot is {len(sql) // 1024} KB. Aggregate it, or load it as a table and pass live=True")
        return sql
