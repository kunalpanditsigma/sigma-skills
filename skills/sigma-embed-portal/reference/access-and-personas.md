# Access, row-level security and personas

## Persona design

Two or three personas is the sweet spot. Each should prove one thing:

| Persona | `user_attributes` | `account_type` | Proves |
|---|---|---|---|
| Internal / leadership | `ALL` | `Pro` | Sees everything; can edit, explore and write back. |
| Scoped manager | one region / group | `Pro` | Same pages, fewer rows; still a creator. |
| External client | one tenant | `Essential` | Own rows only; drill-down and download, no Edit. |

Keep personas in `config.js` only. The front end gets labels from
`?meta=1`, never identities. A real host app would put its signed-in user
here instead of a persona picker.

## The user attribute

Create one attribute per portal, with default `ALL` so workbook editors still
see every row:

```
POST /v2/user-attributes
{"name": "portal_scope", "description": "Portal RLS scope", "defaultValue": {"type": "string", "val": "ALL"}}
```

Embed users get their value from the JWT's `user_attributes`. You don't need to
assign it to the team.

## RLS in SQL sources (the pattern that holds up)

Wrap every custom-SQL source that holds scoped rows:

```sql
SELECT * FROM (
  -- original query
) src
WHERE {{system::CurrentUserAttributeText::portal_scope}} = 'ALL'
   OR src.REGION  = {{system::CurrentUserAttributeText::portal_scope}}
   OR src.ACCOUNT = {{system::CurrentUserAttributeText::portal_scope}}
```

- Don't use `{{#raw ...}}`: since Dec 2026 some orgs (Azure prod) reject it with "unsupported #raw syntax. Use #identifier or #formula" and every element on the source errors. The plain `{{system::CurrentUserAttributeText::attr}}` token renders as an already-quoted SQL string literal, so don't wrap it in quotes.
- `OR` across levels (region or account) lets one attribute serve every
  persona.
- Everything downstream inherits it: child tables, charts, KPIs, exports, the
  workbook agent and reports whose SQL uses the same wrap.
- Filtering in the workbook instead (an access formula column plus a table
  filter) also isolates rows, but it got in the way of drill-down. Prefer SQL.
- If the spec was verified before the attribute existed, verification caches
  "User attribute not found" for that exact SQL text. Change the text (add a
  `/* rls */` comment) to clear it.
- A text element like `{{ CurrentUserAttributeText("portal_scope") }}` with no
  table reference has rendered "null". Derive labels ("Showing: West") from
  the RLS'd source instead, for example a distinct count or a max of the
  scope column.

## Teams and grants

One team for every persona; RLS does the separation.

```
POST /v2/teams                       {"name": "Portal Embed Users", "description": "..."}   -> teamId
POST /v2/workbooks/{id}/grants       {"grants": [{"grantee": {"teamId": "<id>"}, "permission": "explore"}]}
POST /v2/reports/{id}/grants         {"grants": [{"grantee": {"teamId": "<id>"}, "permission": "view"}]}
```

- Put the team name in `EMBED_TEAMS` exactly as created.
- `explore` is enough for `Pro` personas to explore and save their own views.
  Grant `edit` only if a persona must change the published workbook.
- Creating teams and grants is a sharing change. Confirm with the user first;
  automated approval checks may block it until they do.
- Sharing you didn't add usually comes from the folder the workbook sits in.

## Account types

- `account_type` gates tools per persona with no grant changes. `Pro` gives Edit,
  Explore and write-back. `Essential` keeps drill-down, keep/exclude,
  underlying data and download, but no Edit button.
- A built-in explorer-style type can still edit workbooks, so it won't hide
  Edit. Check the org's account types (Administration → Account types) and add
  any custom names to `RANK` in `embed-url.js` if you gate views on them.
- Write-back (input tables, forms) needs a type with input-table rights and the
  table's "editable in published version" setting.
