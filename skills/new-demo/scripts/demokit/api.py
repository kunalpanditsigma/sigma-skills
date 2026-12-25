"""Sigma REST access shared by every demo: auth, publish, export, screenshots, one-off SQL.

Settings come from ~/.config/sigma/demokit.json; a build folder's demo.json overrides any key.
Uses the current endpoints (POST /v2/workbooks, PUT /v2/workbooks/{id}/contents), not the retired /spec ones.
"""
import csv, hashlib, io, json, os, sys, tempfile, threading, time, urllib.error, urllib.parse, urllib.request
import concurrent.futures as cf

GLOBAL = os.path.expanduser("~/.config/sigma/demokit.json")
WAIT = (204, 404, 409, 425)          # export not ready yet
_lock = threading.Lock()


def settings(build_dir="."):
    s = {}
    for p in (GLOBAL, os.path.join(build_dir, "demo.json")):
        if os.path.exists(p):
            with open(p) as f: s.update(json.load(f))
    return s


class ApiError(RuntimeError): pass
class LiveChanged(RuntimeError): pass


class Sigma:
    def __init__(self, build_dir="."):
        self.dir = os.path.abspath(build_dir); self.cfg = settings(build_dir)
        path = os.path.expanduser(os.environ.get("SIGMA_ENV_FILE") or self.cfg["env"])
        self.env = {}
        with open(path) as f:
            for line in f:
                line = line.strip().replace("export ", "", 1)
                if "=" in line and not line.startswith("#"):
                    k, v = line.split("=", 1); self.env[k.strip()] = v.strip().strip("\"'")
        self.base = self.env["SIGMA_BASE_URL"].rstrip("/")
        key = hashlib.sha256((self.base + self.env["SIGMA_CLIENT_ID"]).encode()).hexdigest()[:12]
        self.tokfile = os.path.join(tempfile.gettempdir(), f"demokit_{os.getuid()}_{key}")
        self.conn, self.folder = self.cfg.get("connection_id"), self.cfg.get("folder_id")

    def token(self, fresh=False):
        with _lock:
            if not fresh and os.path.exists(self.tokfile) and time.time() - os.path.getmtime(self.tokfile) < 3000:
                with open(self.tokfile) as f: return f.read().strip()
            body = urllib.parse.urlencode({"grant_type": "client_credentials", "client_id": self.env["SIGMA_CLIENT_ID"],
                                           "client_secret": self.env["SIGMA_CLIENT_SECRET"]}).encode()
            r = urllib.request.Request(self.base + "/v2/auth/token", data=body, headers={"Content-Type": "application/x-www-form-urlencoded"})
            with urllib.request.urlopen(r, timeout=30) as resp: t = json.load(resp)["access_token"]
            fd = os.open(self.tokfile, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with os.fdopen(fd, "w") as f: f.write(t)
            return t

    def raw(self, method, path, body=None, timeout=240, accept="application/json", _retry=True):
        r = urllib.request.Request(self.base + path, data=None if body is None else json.dumps(body).encode(), method=method,
                                   headers={"Authorization": "Bearer " + self.token(), "Content-Type": "application/json", "Accept": accept})
        try:
            with urllib.request.urlopen(r, timeout=timeout) as resp: return resp.status, resp.read()
        except urllib.error.HTTPError as e:
            if e.code == 401 and _retry:
                self.token(fresh=True); return self.raw(method, path, body, timeout, accept, False)
            return e.code, e.read()

    def call(self, method, path, body=None, timeout=240):
        code, raw = self.raw(method, path, body, timeout)
        if code >= 300: raise ApiError(f"{method} {path} -> {code}: {raw.decode(errors='replace')[:1500]}")
        return json.loads(raw) if raw else {}

    # ---- workbooks
    def live(self, wid): return self.call("GET", f"/v2/workbooks/{wid}?includeContents=true")

    def dry_run(self, spec):
        return self.call("POST", "/v2/workbooks", {"dryRun": True, "name": spec["name"], "folderId": spec["folderId"], "contents": spec["document"]}, 900)

    def publish(self, spec, force=False):
        """Create, or replace the workbook recorded in .demokit_state.json. Refuses to overwrite edits made in the Sigma UI."""
        sf = os.path.join(self.dir, ".demokit_state.json"); st = {}
        if os.path.exists(sf):
            with open(sf) as f: st = json.load(f)
        wid = st.get("workbookId")
        if wid:
            try: cur = self.live(wid)
            except ApiError as e:
                if "inode_archived" not in str(e): raise
                print("The previous workbook was deleted in Sigma; creating a new one."); st, wid = {}, None
        if wid:
            ver = cur.get("documentVersion")
            if not force and st.get("documentVersion") is not None and ver != st["documentVersion"]:
                bak = os.path.join(self.dir, f"live_v{ver}.json")
                with open(bak, "w") as f: json.dump(cur, f, indent=1)
                raise LiveChanged(f"The live workbook was edited since the last publish (v{st['documentVersion']} -> v{ver}). Saved it to {bak}. "
                                  "Port those edits into build.py, then publish with --force.")
            self.call("PUT", f"/v2/workbooks/{wid}/contents", {"contents": spec["document"], "documentVersion": ver}, 900)
        else:
            r = self.call("POST", "/v2/workbooks", {"name": spec["name"], "folderId": spec["folderId"], "contents": spec["document"]}, 900)
            wid = r.get("workbookId") or r["id"]
            with open(sf, "w") as f: json.dump({"workbookId": wid}, f)       # keep the id even if the next call fails
        cur = self.live(wid)
        st = {"workbookId": wid, "documentVersion": cur.get("documentVersion"), "url": cur.get("url")}
        with open(sf, "w") as f: json.dump(st, f, indent=1)
        return st

    def delete(self, wid): return self.raw("DELETE", f"/v2/files/{wid}")[0]

    # ---- exports
    def _export(self, wid, body, timeout, poll):
        q = self.call("POST", f"/v2/workbooks/{wid}/export", body)["queryId"]; end = time.time() + timeout
        while time.time() < end:
            code, d = self.raw("GET", f"/v2/query/{q}/download", accept="*/*")
            if code == 200 and d: return d
            if code != 200 and code not in WAIT: raise ApiError(f"export {code}: {d.decode(errors='replace')[:400]}")
            time.sleep(poll)
        raise ApiError(f"export timed out after {timeout}s")

    def csv(self, wid, eid, rows=20, timeout=240, poll=0.7):
        d = self._export(wid, {"elementId": eid, "format": {"type": "csv"}, "rowLimit": rows}, timeout, poll)
        return list(csv.reader(io.StringIO(d.decode("utf-8-sig"))))

    def shot(self, wid, page, out, timeout=300):
        d = self._export(wid, {"pageId": page, "format": {"type": "png", "layout": "landscape"}}, timeout, 2)
        with open(out, "wb") as f: f.write(d)
        return out

    def shots(self, wid, pages, outdir):
        os.makedirs(outdir, exist_ok=True)
        with cf.ThreadPoolExecutor(4) as ex:
            fs = {p: ex.submit(self.shot, wid, p, os.path.join(outdir, p + ".png")) for p in pages}
            out = {}
            for p, f in fs.items():
                try: out[p] = f.result()
                except Exception as e: out[p] = "FAIL " + str(e)[:300]
            return out

    def sql(self, statement, cols, rows=5000, timeout=300):
        """Run one SQL statement through a throwaway workbook (always deleted). Returns [header, *rows] as strings."""
        spec = {"name": "TEMP demokit query (safe to delete)", "folderId": self.folder, "contents": {
            "kind": "workbook", "schemaVersion": 1, "pages": [{"id": "p", "name": "P"}],
            "elements": [{"id": "q", "kind": "table", "name": "Q", "source": {"kind": "sql", "connectionId": self.conn, "statement": statement},
                          "columns": [{"id": f"c{i}", "formula": f"[Custom SQL/{c}]", "name": c} for i, c in enumerate(cols)]}],
            "layout": '<?xml version="1.0" encoding="utf-8"?>\n<Page type="grid" gridTemplateColumns="repeat(24, 1fr)" gridTemplateRows="auto" id="p">\n'
                      '  <Element elementId="q" gridColumn="1 / 25" gridRow="1 / 10"/>\n</Page>\n'}}
        r = self.call("POST", "/v2/workbooks", spec); wid = r.get("workbookId") or r["id"]
        try: return self.csv(wid, "q", rows, timeout)
        finally:
            code = self.delete(wid)
            if code >= 300: print(f"WARNING: temp workbook {wid} was not deleted ({code})", file=sys.stderr)
