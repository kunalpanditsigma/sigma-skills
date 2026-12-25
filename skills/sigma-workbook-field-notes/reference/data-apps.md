# Data apps: input tables, actions, forms, agents

## Input tables

- Need a write-enabled connection. If the data connection is read-only, put
  input tables on a write-enabled one, and don't Lookup or Rollup across the
  two connections.
- Column type `"date"` is rejected; use `"datetime"`. Unknown column keys are
  accepted silently. A number column's `format` is dropped on round trip.
- On some connections (seen on Redshift) input tables created by PUT need
  UPPERCASE column ids; lowercase-hyphen ids got no storage columns
  ("Column ... does not exist"). Re-create under a new element id. On
  Databricks, use underscore ids: they become the physical column names.
- **"Editable in published version" is a UI-only setting** and is required for
  agent writes and published-view entry ("Manual commit is not enabled for this
  input table"). `inputMode: "edit"` doesn't set it.
- Linked input tables over a SQL table work (keys + override + `Coalesce`);
  their row order isn't preserved. A list control filter on an input table
  works.
- A union source is rejected; merge live and imported rows with a Rollup.
- Styling an input table (staging 2026-12-10): `name: {visibility: hidden}`, `tableComponents.summaryBar: hidden`,
  `tableStyle.textStyles.header|cell` (`backgroundColor`, `fontSize`, header `color`), a top-level `sort`, element
  `style.backgroundColor/borderRadius` and conditional formats all round-trip. Per-column `style.width` is dropped, so
  shorten column names to stop header truncation.
- To hide an input table's title **and keep it referenceable** by name (`[My Table/Col]` from KPIs, children,
  charts), use `"name": {"text": "My Table", "visibility": "hidden"}`; a bare `{"visibility": "hidden"}` drops the
  name. Round-trips and compiles (staging, 2026-12-14).

## Input table house style (default for every input table)

The house look since 2026-12-10, matched to a custom plugin's cards. Recolour the hexes to the
client's brand: the hairline border, the muted header text, and the accent's lightest tint.

```python
CARD = {"backgroundColor": "#FFFFFF", "borderColor": "#E6E8EE", "borderWidth": 1, "borderRadius": "round"}
els += [
  {"id": "x-card", "kind": "container", "style": CARD},
  {"id": "x-ttl", "kind": "text", "verticalAlign": "center",
   "body": sp("Forecast drivers", 15, INK, True) + "\n\n" + sp("What to type, and what redraws when you do.", 12, MUTED)},
  {"id": "x-key", "kind": "text", "verticalAlign": "center",          # colour key, top right
   "body": sp("■", 16, "#C9D7F5") + sp(" editable", 11, INK2) + sp("   ■", 16, "#F5D9AE") + sp(" edited", 11, INK2)},
  {"id": "x-tbl", "kind": "input-table", "name": "Forecast Drivers", "inputMode": "edit",
   "source": {"kind": "linked", "from": "<baseline sql table>"},
   "columns": [...key columns (order/key columns hidden: True)...,
               {"id": "x-your", "type": "number", "name": "Your New ARR"}, {"id": "x-note", "type": "text", "name": "Note"},
               {"id": "x-eff", "formula": "Coalesce([Your New ARR], [Baseline New ARR])", "name": "Forecast New ARR"}],
   "name": {"visibility": "hidden"},
   "tableComponents": {"summaryBar": "hidden"},
   "tableStyle": {"preset": "presentation", "cellSpacing": "medium",
                  "textStyles": {"header": {"backgroundColor": "#FFFFFF", "fontSize": 11, "color": "#8B92A1"},
                                 "cell": {"backgroundColor": "#FFFFFF", "fontSize": 12}}},
   "sort": [{"columnId": "<order col>", "direction": "ascending"}],
   "style": {"backgroundColor": "#FFFFFF", "borderRadius": "round"},
   "conditionalFormats": [
     {"type": "single", "columnIds": ["x-your", "x-note"], "condition": "formula", "formula": "[<order col>] >= 0",
      "style": {"backgroundColor": "#F3F6FD"}},                                        # editable tint (always true)
     {"type": "single", "columnIds": ["x-your", "x-eff"], "condition": "formula", "formula": "IsNotNull([Your New ARR])",
      "style": {"backgroundColor": "#FFF4E5", "color": "#9A5B13"}}]}]                    # edited = amber, one per Your column
layout = ('<Container elementId="x-card" type="grid" gridColumn="1 / 25" gridRow="1 / 23" gridTemplateColumns="repeat(24, 1fr)" gridTemplateRows="auto">'
          '<Element elementId="x-ttl" gridColumn="1 / 20" gridRow="1 / 3"/><Element elementId="x-key" gridColumn="20 / 25" gridRow="1 / 3"/>'
          '<Element elementId="x-tbl" gridColumn="1 / 25" gridRow="3 / 22"/></Container>')
```

- Theme: pale canvas (`baseCanvasSurface` like `#F5F6F8`), `borderRadius: "round"`, Inter.
- Column order: key/label columns, read-only baselines, then the tinted "Your …" inputs plus a Note, then the
  Coalesce effective columns. Compact money format `$.3~s`. Size the table for every row (about 1.6 grid rows per
  data row, plus header) so nothing scrolls.
- The table face stays Sigma's UI font and the row-number column can't be hidden; everything else above round-trips.
- Rows survive PUTs. Moving an input table to another connection is rejected;
  it needs a new element id.
- Workbook copy (`POST /v2/workbooks/{id}/copy`): the copy's input tables share
  storage at first and fork to new tables on its first PUT, history carried.
- Don't query input-table storage (`SIGDS_<uuid>`) directly; it has id-named
  columns plus a write-ahead log.

## Reading write-back from elsewhere

Reports can't source a workbook element. To read input-table rows in a report
or another tool, use the input table's warehouse view or audit log
(`input_table_audit_log_<uuid>`): `DATA_CHANGE` rows are full snapshots; the
latest `ROW_VERSION` per ID with null `TOMBSTONE_VERSION` is the current row.
On Snowflake the view name keeps the lowercase uuid, so double-quote it
(`SCHEMA."INPUT_TABLE_AUDIT_LOG_<uuid>"`), and its columns are the quoted
lowercase element column ids (`"my_col"`). Find the schema from an input
table element's compiled SQL (`GET /elements/{id}/query`, look for `SIGDS_`).

- **Audit-log column names are not stable.** Adding a column to an input table regenerated its
  `input_table_audit_log_<uuid>` view (Databricks, 2026-11-12): the existing columns switched from their
  ids (`lc_rule`) to display names with underscores (`Rule_Key`); the new column kept its id. Resolve the
  physical names at build time (`POST /v2/connection/{id}/lookup {path}` → `GET /v2/connections/tables/{inodeId}/columns`)
  and alias them, rather than hard-coding.
- Snowflake audit logs have no `CREATED_BY`/`CREATED_AT` columns: the writer is `UPDATED_BY` (the user's email) and the time `UPDATED_AT`; take the first version per `ID` (`FIRST_VALUE(UPDATED_BY) OVER (PARTITION BY ID ORDER BY ROW_VERSION)`) for who created a row. `MIN_BY` isn't usable as a window function there. A new input table's log already holds `SCHEMA_CHANGE` rows, so filter `EVENT_TYPE = 'DATA_CHANGE'`. (staging, 2026-11-28)
- A brand-new, never-written input table compiles to a `where 0 = 1` stub (no `sigds_` name), but on Databricks its
  `input_table_audit_log_<uuid>` view already exists from the save, with the column ids as physical names. Find it in
  `information_schema.columns` by your column ids (e.g. `es_%`) and union it into a SQL source right away. (staging, 2026-12-01)
- Find an input table's storage uuid (= its audit-log uuid) from the compiled SQL:
  `GET /v2/workbooks/{id}/elements/{inputTableId}/query` contains `sigds_<uuid>`. The connection catalog
  (`/v2/connections/paths`) can lag behind new input tables, and sample connections can't read
  `information_schema`.

## Actions

- `update-rows`: `{"tableElementId", "whichRows": {"type": "formula",
  "formula": "[Row ID] = [SelRow]"}, "values": {...}}`; works from buttons and
  agent tools.
- `insert-rows` uses `tableElementId`. Values: plain `Sum()` and
  `Lookup(..., const, ...)` evaluate; `SumIf` gives NULL; a number literal
  Lookup key raises a type error. Use hidden helper columns and `Sum()`.
- If-else: no nesting, no `elseIf`. Chain single-branch steps.
- **Never Lookup into the clicked table from its own on-select condition** (e.g. `Lookup([Requests/Status], [SelId], [Requests/ID])`
  on the Requests table). Sigma saves it as bare `Lookup([Status], ...)`, it verifies and PUTs fine, then the click fails:
  `Could not evaluate formula: Column "[<col-id>]" does not exist`. Instead set a second hidden control from the clicked
  row's column (`set-control-value` with `{type: column, columnId}`) and branch on `[ThatControl] = "..."`. (2026-12-18)
- `clear-control` scope: `{"type": "control", "controlId"}` or
  `{"type": "workbook"}`; `{"type": "page", "page"}` loses the page key.
- `open-url` needs `"openTarget": "_blank"` and a plain string URL (formula URLs
  rejected). Agent tools can only navigate within the same workbook.
- Export effect: formats `excel` / `png` (page or element) and
  `{"type": "external-report", "documentId"}` for a report PDF.
- Email effect: `{"kind": "effect", "effect": "export", "channel": "email",
  "recipients": {"type": "dynamic", "value": {"type": "control", "control": "EscTo"}}`
  (or `{"type": "static", "values": [...]}`), or in an agent tool `{"type": "dynamic", "value": {"type": "agent-input", "inputName": "recipients"}}` so the agent passes addresses it read from a recipients input table (verifies 2026-12-04), `"subject"` / `"messageBody"`
  strings with `{{formula}}`, `"includeLink": true, "linkTo": {"type": "workbook"}}`.
  No SharePoint, OneDrive or webhook channels.
- `successToast` works, but needs `{"title", "showMessage": "shown", "message"}`; `{message}` alone fails verify (`successToast.showMessage: Invalid value: undefined`). On-select directly on a linked input table verifies and compiles (2026-12-01). Control `actions` with trigger `on-change` work.
- `set-control-value` from a column needs the column type to match the control: a number column into a text control fails at click time ("Invalid value for control …: Invalid column type") even though verify passes. Add a hidden `Text(...)` helper column for text controls. (2026-12-01)
- Table `on-select` → `set-control-value` / `set-form-values` /
  `open-overlay` is the drawer pattern: selection controls on the Data page's
  "Selection state" tab, drawer reads them.
- Write-back buttons can't be click-tested headlessly. Say so, and ask the
  user to click through once.

## Forms

- Native forms are single-column: `layout.columns` and per-field `width` verify
  and are dropped. No heading or section field types. Always hide the header
  (see SKILL.md).
- Dropdown option `label` is dropped (values only). A dropdown can source a
  table: `"source": {"kind": "source", "source": {"kind": "table",
  "elementId"}, "columnId"}`.
- Form-field values are usable only in actions hosted by the same form; no
  cross-form submit button.
- On-submit supports `set-control-value` from a form field, `insert-rows`,
  export/email, `reset-form`, `close-overlay`.
- `fieldLabels.width` 0.25 works; 0.3 is rejected.
- Forms are cheap: three 150-field forms verified in 2 s, where ~450 separate
  controls timed out.

## Modals and drawers

- Overlay pages hold modals and drawers; a tabbed container works inside one.
- Hide a modal's default Primary / Secondary footer buttons with `"modal": {..., "footer": {"primaryCta": {"visible": "hidden"},
  "secondaryCta": {"visible": "hidden"}}}`; `footer.primary.visibility` and similar spellings are silently dropped.
- `open-document` (`documentId`, `documentType: "report"`) opens a report, but its `controlValues` are dropped on save; to hand values
  to a report use `export` with `source: external-report` + `controlValues` (keys = workbook controls with the report's ids).
  `navigate` only takes `target: {type: "page"}`. (AWS prod, 2026-12-10)
- A guard modal ("pick a row first") is an if-else step before the real action.
- Agent `set-control-value` can't reach a control inside a PANEL ("control could
  not be found"); keep agent-targeted controls on a page.

## Agents

- `greeting` must be an object: `{"mode": "static", "message": ...}`.
- Auto-briefing agent: `greeting: {"mode": "generated", "prompt": "Write the briefing now."}` makes the agent write its first message on open. Point its `dataSources` at tables filtered by a page control (e.g. an Account picker) and say so in the instructions; its queries honour the control, so it briefs whatever is selected (staging, 2026-12-15).
- **Fast agents: one pre-joined source.** An agent given nine sources ran many queries per brief. Give it one control-filtered table with one row and the facts pre-summarised as text columns (warehouse SQL + Lookup, plus Rollup for live input-table rows) and tell it to run a single query: the brief took one query and about 19 s.
- Tools: `{"toolId", "kind": "action", "steps": [{"kind": "effect", "effect":
  ..., "values": {"col": {"type": "agent-input", "inputName"}}}]}`. A tool can
  `set-control-value` then `update-rows` on that control.
- Hidden table columns are invisible to agents; give the agent an unhidden
  source.
- Write tools need the input table "Editable in published version" (UI).
- Headless run: `POST /v2/workbooks/{id}/agents/{agentId}` with
  `{"messages": [{"role", "content"}]}`.
- Instructions: require a readback and explicit confirmation before any write;
  never name internal tables or models.
- `automatedActions` triggers: only `"schedule"`.

- **Cortex Agent as a tool (2026-12-09):** `{"toolId": ..., "kind": "warehouse-agent", "name": ...,
  "description": ..., "connectionId": ..., "path": [DB, SCHEMA, AGENT_NAME]}` in `agents[].tools`.
  Verify resolves the path against the connection and reports `Warehouse agent not found` when it
  can't see it, which makes it a cheap way to check access. A Sigma agent with only this tool and
  `dataSources: []` works. Headless runs show the call as `analyze_with_cortex_<AGENT>`. It worked
  on a password-auth Snowflake connection, although the docs require OAuth or key-pair. List
  agents with `SHOW AGENTS IN ACCOUNT` from a direct Snowflake session; Sigma custom SQL can't
  run SHOW. Tell the agent to show only figures the Cortex Agent returned: otherwise it builds
  tables with "—" cells.

## Chained guards: put the "not allowed" branch before the write (2026-12-03)

Chained single-branch if-else steps run top to bottom, and conditions are evaluated when each step runs. If the
"allowed" branch writes a new status first, a later "not allowed" branch (`Status != "Submitted"`) is now true and its
error modal opens on top of the success modal. Order guards: null check, then the refusal, then the write.

## Re-query after a write: refresh tick (2026-12-03)

Tables that read an input table through a control-keyed Lookup (scenario plans, roll-ups, KPIs) didn't refresh
after a move in a published view, though an export later showed the right numbers. Add a hidden text control
`ScnTick`, append `If([ScnTick] = "never", "x", "")` to the key formula, and set it to `DateFormat(Now(), "%H%M%S")`
after each write. To set a new record's ID, set-control-value first, then insert from that control, so the ID and the
selection never straddle a minute boundary.

## Multi-select → one row per pick (no bulk insert) (2026-12-03)

There is no bulk insert-rows. Pattern: a multi-select list control filters a child table "Picks Base"; a child of that,
"Picks", adds `Text(RowNumber())` as Pick Rank (rank in a child, so it numbers only filtered rows). The button chains
N top-level if-else steps, each `IsNotNull(Lookup([Picks/ID], "k", [Picks/Pick Rank]))` → insert-rows with values
`Lookup([Picks/col], "k", [Picks/Pick Rank])`. Lookups from other elements see the control-filtered rows (verified by
export with `parameters`). A control in a modal is on the modal's page: put the filtered "Picks Base" table inside the modal
(it doubles as a "selected" preview); its child can live on the Data page. Export `parameters` apply cross-page, so
exports do not prove a cross-page filter works in the UI. An empty multi-select doesn't filter and `IsNull([MultiCtl])` is false, so detect "nothing
picked" as "pick #<row count> exists"; cap N and guard "too many" with pick #N+1. Replace earlier rows in one
update-rows: `whichRows` `IsNotNull(Lookup([Picks/ID], [ID], [Picks/ID]))`.
