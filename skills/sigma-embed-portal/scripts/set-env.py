#!/usr/bin/env python3
"""Push a portal env file to the linked Netlify site, one `netlify env:set` per key.

    python3 set-env.py ~/.sigma-portals/<slug>.env [portal-dir]

Values go straight to the CLI as arguments (never echoed). Driving this from
Python avoids shell-quoting trouble with secrets and with zsh indirect expansion.
Redeploy afterwards: env changes only reach the function on the next deploy.
"""
import os, shutil, subprocess, sys

KEYS = ["CLIENT_ID", "EMBED_SECRET", "EMBED_URL", "REPORT_URL", "EMBED_TEAMS", "SESSION_LENGTH"]

def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    env_file, cwd = sys.argv[1], (sys.argv[2] if len(sys.argv) > 2 else ".")
    netlify = shutil.which("netlify") or os.path.expanduser("~/.npm-global/bin/netlify")
    vals = {}
    for line in open(os.path.expanduser(env_file)):
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            vals[k.strip()] = v.strip().strip('"').strip("'")
    for k in KEYS:
        if not vals.get(k):
            print(f"skip {k} (empty)")
            continue
        if k == "EMBED_SECRET" and len(vals[k]) < 64:
            print(f"warning: EMBED_SECRET is only {len(vals[k])} characters; pasted secrets are often truncated")
        subprocess.run([netlify, "env:set", k, vals[k]], cwd=cwd, check=True, stdout=subprocess.DEVNULL)
        print(f"set {k}")

if __name__ == "__main__":
    main()
