# Deploy and QA

## Credentials

- Create an embed client in Sigma: Administration → Developer access → Create
  → Embedding. The secret is shown once.
- Store it in `~/.sigma-portals/<slug>.env` (template: `portal.env.example`),
  `chmod 600`, outside any repo. Read it silently and never print it.
- Pasted secrets get truncated (seen at 62 of 128 characters, and short by two
  characters). If Sigma rejects the signature, check the length before anything
  else. `set-env.py` warns under 64.

## Local preview

```bash
node scripts/serve-local.mjs <portal-dir> ~/.sigma-portals/<slug>.env 8888
open http://localhost:8888/login.html
```

It serves `public/` and calls the function directly, with no Netlify login.
With placeholder credentials the chrome, persona switching and inspector all
work, and Sigma shows "Invalid kid parameter" in the iframe.

## Netlify

```bash
netlify --version || npm install -g netlify-cli   # may install to ~/.npm-global/bin
netlify status || netlify login                    # free account; opens a browser
cd <portal-dir>
netlify sites:create --name <slug>-embed-portal    # names are global; add a suffix if taken
python3 <skill>/scripts/set-env.py ~/.sigma-portals/<slug>.env .
netlify deploy --prod
```

- The function lives in `netlify/functions/embed-url/` (`embed-url.js` +
  `config.js`), and `/api/embed-url` redirects to it.
- Env changes reach the function only on the next deploy.
- Logs: Netlify → the site → Functions → embed-url.
- Drive `netlify env:set` from `set-env.py`, not a shell loop. zsh
  indirect expansion over secret names has tripped safety checks and quoting.
- Changing personas or views is a `config.js` edit and a redeploy. The
  workbook doesn't change.

## Checks before handing over

```bash
U=https://<slug>-embed-portal.netlify.app
curl -s -o /dev/null -w "%{http_code}\n" $U/
curl -s "$U/api/embed-url?meta=1"
for p in <persona ids>; do curl -s "$U/api/embed-url?persona=$p" | python3 -c 'import sys,json; d=json.load(sys.stdin); print(d.get("persona"), d.get("view"), d.get("error",""))'; done
```

Then screenshot each persona and view **through the portal**:

```bash
node scripts/cdpshot.mjs "$U/login.html" shot.png 45000 1600 1000 \
  "sessionStorage.setItem('portal_signed_in','true'); location.href='index.html?persona=client&view=overview'"
```

The trailing JS runs after the wait and navigates, so take a second shot of
`index.html?...` directly once the session flag is set, or remove the sign-in
gate while testing.

- A signed URL opened top-level renders blank in headless Chrome. Load the
  portal page instead.
- Use a real-time wait (30–60 s). `--virtual-time-budget` hangs on Sigma.
- Headless Chrome won't go below about 500 px wide.
- `?inspect=claims|token|url` opens the inspector for a screenshot.
- Compare row counts between personas (a KPI or table footer) to prove RLS.
- One transient "We've encountered an error!" on first load has cleared on
  retry. Re-run before you debug.

## Troubleshooting

| Symptom | Cause |
|---|---|
| "You don't have permission to access this page" | `teams` empty, misspelt or without a grant; or the workbook isn't published. |
| "Invalid kid parameter" | `kid` missing or not the embed client id; `CLIENT_ID` env var unset or wrong. |
| Signature rejected | Truncated `EMBED_SECRET`, or a secret from a different org or client. |
| Works once, fails on reload | The URL was reused. Sign a new one every load (the template does). |
| No Edit / Explore | Page-level URL, `:menu_position` not `top`, or a non-creator account type. |
| Every persona sees everything | The SQL source isn't wrapped, or the attribute name differs from the JWT key. |
| "User attribute not found" after creating it | Cached verification. Change the SQL text. |
| `/api/embed-url` 404 | `netlify.toml` redirect missing, or the function folder isn't deployed. |
| 500 from the function | Missing env var (the error says which) or no redeploy after setting it. |
