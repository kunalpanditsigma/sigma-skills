"""Start a demo: create the build folder, copy the starter files, and pull the customer's latest Gong calls.

  new.py "Customer Name" [--search "name in Gong"] [--calls 2] [--days 120] [--all] [--no-gong]
"""
import argparse, json, os, re, shutil, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from demokit import gong
from demokit.api import Sigma, settings

a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
a.add_argument("customer"); a.add_argument("--search"); a.add_argument("--calls", type=int, default=2); a.add_argument("--days", type=int, default=120)
a.add_argument("--all", action="store_true", help="include calls you were not on"); a.add_argument("--no-gong", action="store_true"); a.add_argument("--dir", help="parent folder (default: builds_dir in demokit.json)")
o = a.parse_args(); slug = re.sub(r"[^a-z0-9]+", "-", o.customer.lower()).strip("-")
d = os.path.join(os.path.expanduser(o.dir or settings()["builds_dir"]), slug)
if os.path.exists(d): sys.exit(f"{d} already exists. Work in it, or use a more specific name.")
os.makedirs(d); T = os.path.join(os.path.dirname(HERE), "templates")
for f in ("build.py", "data.py", "brief.md"):
    with open(os.path.join(T, f)) as s, open(os.path.join(d, f), "w") as t: t.write(s.read().replace("{{CUSTOMER}}", o.customer.replace('"', "'")).replace("{{SCRIPTS}}", HERE))
with open(os.path.join(d, "demo.json"), "w") as f: json.dump({"customer": o.customer}, f, indent=1)
print("created", d)
if not o.no_gong:
    try:
        s = Sigma(d); found = gong.find(s, o.search or o.customer, o.days, o.all, o.calls)
        for c in found: 
            p, got, want = gong.pull(s, c, os.path.join(d, "calls")); print(f"call  {p}  {got:,}/{want:,} characters")
        if not found: print("no Gong calls matched. Try gong.py list <name> --all --days 365")
    except Exception as e: print("Gong pull failed (the folder is still ready):", str(e)[:300])
