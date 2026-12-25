"""Pull Gong call transcripts from a warehouse copy of Gong calls (`gong_table` in demokit.json) through the Sigma REST API.

  gong.py list [customer] [--days 60] [--all]     recent calls (yours by default; --all = anyone's)
  gong.py pull <customer|call id> --out DIR [--last 2]   full transcript + Gong's brief, as markdown

Transcripts are confidential customer data: they stay in the build folder's calls/ and never go into a workbook.
If your table names its columns differently, edit the SQL in where(), find() and pull().
The MCP query tool may truncate long text, so transcripts are read over REST and their length is checked.
"""
import argparse, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from demokit.api import Sigma

q = lambda s: "'" + str(s).replace("\\", "\\\\").replace("'", "''") + "'"
COLS = ["CALL_ID", "CALL_DATE", "ACCOUNT", "TITLE", "MINUTES", "CHARS"]


def where(cfg, who, days, everyone):
    w = [f"GONG_CALL_DATE BETWEEN DATEADD('day', -{int(days)}, CURRENT_DATE) AND CURRENT_DATE", "FULL_TRANSCRIPT IS NOT NULL"]
    if not everyone: w.append(f"CONTAINS(LOWER(INTERNAL_PARTICIPANT_EMAILS), {q(cfg['gong_user'].lower())})")
    if who:
        if re.fullmatch(r"\d{12,}", who): return [f"GONG_CONVERSATION_ID = {q(who)}"]
        w.append(f"(CONTAINS(LOWER(ACCOUNT_NAME), {q(who.lower())}) OR CONTAINS(LOWER(GONG_CALL_TITLE), {q(who.lower())}))")
    return w


def find(s, who=None, days=60, everyone=False, limit=25):
    sql = (f"SELECT GONG_CONVERSATION_ID::TEXT CALL_ID, TO_CHAR(GONG_CALL_DATE, 'YYYY-MM-DD') CALL_DATE, ACCOUNT_NAME ACCOUNT, GONG_CALL_TITLE TITLE, "
           f"ROUND(GONG_CALL_RECORDING_DURATION_MIN)::TEXT MINUTES, LENGTH(FULL_TRANSCRIPT)::TEXT CHARS FROM {s.cfg['gong_table']} "
           f"WHERE {' AND '.join(where(s.cfg, who, days, everyone))} ORDER BY GONG_CALL_RECORDING_START_AT_UTC DESC LIMIT {int(limit)}")
    return [dict(zip(COLS, r)) for r in s.sql(sql, COLS, limit)[1:] if r]


def pull(s, call, out):
    cols = ["BRIEF", "NEXT_STEPS", "EXTERNAL_PEOPLE", "URL", "TRANSCRIPT"]
    sql = (f"SELECT GONG_CALL_SPOTLIGHT_BRIEF BRIEF, GONG_CALL_SPOTLIGHT_NEXT_STEPS NEXT_STEPS, EXTERNAL_PARTICIPANT_NAMES EXTERNAL_PEOPLE, GONG_CALL_URL URL, "
           f"FULL_TRANSCRIPT TRANSCRIPT FROM {s.cfg['gong_table']} WHERE GONG_CONVERSATION_ID = {q(call['CALL_ID'])} LIMIT 1")
    r = dict(zip(cols, s.sql(sql, cols, 1)[1])); want, got = int(float(call["CHARS"].replace(",", ""))), len(r["TRANSCRIPT"])
    note = "" if got >= want * 0.98 else f"\n> INCOMPLETE: {got:,} of {want:,} characters came back.\n"
    os.makedirs(out, exist_ok=True)
    slug = re.sub(r"[^a-z0-9]+", "-", call["TITLE"].lower()).strip("-")[:60]
    p = os.path.join(out, f"{call['CALL_DATE']}-{slug}.md")
    with open(p, "w") as f:
        f.write(f"# {call['TITLE']}\n\n{call['CALL_DATE']} · {call['ACCOUNT']} · {call['MINUTES']} min · {r['URL']}\n\nCustomer side: {r['EXTERNAL_PEOPLE']}\n{note}\n"
                f"## Gong brief\n\n{r['BRIEF']}\n\n## Next steps\n\n{r['NEXT_STEPS']}\n\n## Transcript\n\n{r['TRANSCRIPT']}\n")
    return p, got, want


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("cmd", choices=["list", "pull"]); a.add_argument("who", nargs="?"); a.add_argument("--days", type=int, default=60)
    a.add_argument("--all", action="store_true"); a.add_argument("--last", type=int, default=1); a.add_argument("--out", default="calls")
    o = a.parse_args(); s = Sigma()
    calls = find(s, o.who, o.days, o.all, o.last if o.cmd == "pull" else 25)
    if not calls: sys.exit("No calls with a transcript matched. Try --days 180, or --all for calls you were not on.")
    if o.cmd == "list":
        for c in calls: print(f"{c['CALL_DATE']}  {c['CALL_ID']:>20}  {c['MINUTES']:>4} min  {c['ACCOUNT'][:32]:32}  {c['TITLE'][:70]}")
    else:
        if not o.who: sys.exit("pull needs a customer name or call id")
        bad = 0
        for c in calls:
            p, got, want = pull(s, c, o.out); bad += got < want * 0.98
            print(f"{p}  {got:,}/{want:,} characters")
        sys.exit(1 if bad else 0)
