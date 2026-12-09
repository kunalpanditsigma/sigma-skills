# JWT claims and embed URLs

## The token

HS256, signed with the embed secret. The template signs with Node's `crypto`
(an HMAC), so the function has no npm dependencies.

Header: `{"alg": "HS256", "typ": "JWT", "kid": "<embed client id>"}`. `kid` is
required. Without it Sigma answers "Invalid kid parameter" or "expected
string, received undefined → at kid".

| Claim | Value | Notes |
|---|---|---|
| `sub` | the viewer's email | Sigma provisions an embed user per new `sub`. Use fictional people on a domain you control. |
| `iss` | embed client id | Same value as `kid`. |
| `jti` | random UUID | Single use: a URL can be loaded once. |
| `iat` / `exp` | seconds | `exp` is required, at most 30 days after `iat`. |
| `account_type` | `Pro`, `Essential`, … | What the viewer can do (see access-and-personas.md). |
| `teams` | `["<team name>"]` | Names, case-sensitive. The team holds the grants. |
| `first_name`, `last_name` | strings | Display name in Sigma (comments, the agent, audit logs). |
| `user_attributes` | `{"<attr>": "<value>"}` | Drives RLS. The attribute must already exist in the org. |

## URL parameters

`<workbook or report URL>?:jwt=<token>&:embed=true&...`

| Parameter | Use |
|---|---|
| `:nodeId=<pageId>` | Open a workbook on a page. Page ids are `pages[].id` in the workbook spec. |
| `:menu_position=none` | No Sigma toolbar: the portal sidebar is the only navigation. |
| `:menu_position=top` | Toolbar with Edit / Explore (creator account types only). |
| `:menu_position=bottom` | Sigma's default; fine for reports. |
| `:hide_folder_navigation=true` | Hide Sigma's folder chrome. |
| `<ControlId>=<value>` | Set a control. Use the control's id from the spec and URL-encode the value. |

- **Edit and Explore show only on a workbook-level URL** with
  `:menu_position=top`. A page URL (`<workbook>/page/<id>`) embeds fine but
  hides them, and so does the bottom menu.
- **Control values pre-filter but aren't security.** The viewer can change
  them. Use them to open a scoped persona on "their" tenant and leave
  isolation to RLS. Name per-persona controls in `config.js` (`controls`).
- **Reports** embed the same way with `REPORT_URL`. A report control set by the
  persona's RLS needs no URL value: the report's SQL is already filtered.
- Keep the workbook URL in `EMBED_URL` without a query string. The function
  strips one if present.

## Workbook prep for embedding

- Remove the workbook's own sidebar panel (or its page tabs) when the portal
  has a sidebar, otherwise viewers get two navigations. Put the logo in the
  header panel instead.
- Dense pages fit better zoomed out: set `--zoom: 0.8` in `portal.css`. The
  iframe is enlarged, then scaled back, so Sigma lays out at the bigger size.
- Compact headers for embed (fewer grid rows, smaller titles): the host app
  already says whose portal it is.
- A Sandbox page (one flat, RLS'd table) gives creator personas a spreadsheet to
  explore. Mark the view `minAccount: 'Pro'`.

## The JWT inspector

The key button opens a drawer with three tabs, all from the function's
response (`jwt.header`, `jwt.payload`, `jwt.token`, `url`):

- **Claims**: row-level security first (attribute → value and what it means),
  then identity, access and session claims, each with a one-line explanation.
  Edit `CLAIM_INFO` in `app.js` to tell the client's story.
- **Token**: the three Base64URL segments, colour-coded, and the decoded
  header and payload.
- **Embed URL**: every parameter on its own row. *Open in new tab* and *Copy
  URL* sign a fresh URL, because the iframe has used the current one.

It's what makes the demo land with technical buyers: "this is all your
server sends, and the secret never leaves it". Leave it out for a
production-looking portal by deleting `#jwtBtn` and `#jwtModal`.
