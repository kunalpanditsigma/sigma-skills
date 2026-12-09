---
name: sigma-embed-portal
description: >-
  Build and deploy a branded host-app portal that embeds a Sigma workbook or
  report with a server-signed JWT: a persona switcher that changes row-level
  security and account type, sidebar navigation to workbook pages, a JWT
  inspector, and an optional demo sign-in, hosted on Netlify with one
  dependency-free signing function. Use when the user asks for an "embed
  portal", an embedded analytics demo, a customer-facing or multi-tenant
  portal, "show the JWT", "view as" personas, or when an embed shows "You
  don't have permission", "Invalid kid", loads blank, or hides Edit/Explore.
---

# Sigma embed portal

A host app the client recognises as theirs, with Sigma inside it. The browser
never sees a secret: a Netlify function signs a JWT for the chosen persona and
returns a single-use URL that the page drops into an iframe. Switching persona
re-signs with different `user_attributes` and `account_type`, so the same
workbook shows each viewer only their rows and only the tools they're allowed.

These notes come from six portals built between October and November 2026:
client portals, multi-tenant SaaS and internal hubs. Use
with `sigma-workbook-field-notes` for the workbook itself and `sigma-api` for
REST credentials.

## Workflow

1. **Agree the story first**, in one line each: who the personas are (two or
   three: an internal "sees everything" user, a scoped manager, an external
   client), what each may see (the RLS value) and do (the account type), and
   which pages and report the sidebar offers.
2. **Prepare the workbook** (`reference/access-and-personas.md`): one user
   attribute with default `ALL`, wired into every SQL source; one team holding
   the grants (explore on the workbook, view on the report); remove the
   workbook's own sidebar panel if the portal provides navigation.
3. **Copy `templates/portal/`** to a build folder and edit
   `netlify/functions/embed-url/config.js` (company, personas, views, page
   ids). The front end reads everything from `/api/embed-url?meta=1`, so the
   config is the only place personas live.
4. **Brand it** from the client's public site: logo, favicon, two or three
   colours and the web font go into the `:root` block of
   `public/styles/portal.css`. Build your own shell in their style. Don't
   copy their page HTML, scripts or trackers. Keep it calm: brand colour on the
   sidebar and accents, light cards, no saturated fills.
5. **Preview locally** with `scripts/serve-local.mjs` (no Netlify login
   needed), and screenshot with `scripts/cdpshot.mjs`.
6. **Deploy** (`reference/deploy-and-qa.md`): create the site, push secrets with
   `scripts/set-env.py`, `netlify deploy --prod`, then check
   `/api/embed-url?meta=1`, sign as each persona, and screenshot each persona
   and view through the portal.
7. **Hand over** the URL, the persona list, and what each persona proves.
   Offer `?persona=<id>&view=<id>` deep links for the demo script.

## Rules that keep embeds working

1. **Sign on the server only.** The secret lives in Netlify env vars and in
   `~/.sigma-portals/<slug>.env` (chmod 600, outside any repo), never in
   `public/`.
2. **`kid` = the embed client id** in the JWT header, and `iss` = the same id.
   A missing or wrong `kid` gives "Invalid kid parameter".
3. **The team must exist and hold the grants.** An empty `teams` claim, a
   misspelt team (names are case-sensitive) or a team without access gives
   "You don't have permission to access this page".
4. **Every token works once** (`jti`). To open the embed in a new tab, sign a
   fresh URL. Reusing the iframe's URL fails.
5. **Edit / Explore need a workbook-level URL** with `:menu_position=top` and
   a creator account type. Open a page with `:nodeId=<pageId>`. A page URL
   (`/page/<id>`) or the default bottom menu hides the tools. Use
   `:menu_position=none` when the portal sidebar is the only navigation.
6. **Gate what each persona can do with `account_type`**, not with grant
   changes: `Pro` for people who edit or write back, `Essential` for
   drill-down, underlying data and download without Edit. Also enforce
   persona-only views in the function, not just by hiding nav items.
7. **Real isolation is user-attribute RLS in SQL.** Passing a control value on
   the URL (`&Region=West`) only pre-filters, and the viewer can change it.
8. **`exp` is required and at most 30 days.** Short sessions time out mid-demo;
   set `SESSION_LENGTH` to suit the audience.
9. **Demo sign-in picks an account; it never asks for a password.** Label the
   portal as a demo, collect nothing, and use fictional people on a domain you
   control (`example.com`) for `sub`.

## Reference

- `reference/jwt-and-urls.md`: claims, URL parameters, page and report
  embeds, control values, the inspector.
- `reference/access-and-personas.md`: user attributes, RLS in SQL sources,
  teams and grants, account types, persona design.
- `reference/deploy-and-qa.md`: Netlify setup, env vars, local preview,
  headless screenshots, troubleshooting.
- Template: `templates/portal/` (`netlify.toml`, `netlify/functions/embed-url/`
  `{embed-url.js, config.js}`, `public/{index.html, app.js, login.html,
  styles/portal.css}`, `portal.env.example`).
- Scripts: `scripts/serve-local.mjs`, `scripts/set-env.py`,
  `scripts/cdpshot.mjs`.
