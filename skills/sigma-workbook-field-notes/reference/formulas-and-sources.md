# Formulas and sources

## Sources

| Kind | Shape | References |
|---|---|---|
| Custom SQL | `{"kind": "sql", "statement", "connectionId"}` | `[Custom SQL/COL]` inside; `[<element name>/COL]` elsewhere |
| Warehouse table | `{"kind": "warehouse-table", ...}` | snake_case becomes Title Case: `id_user` → `[sf_user/Id User]` |
| Data model | `{"kind": "data-model", "dataModelId", "elementId"}` | `[<DM element name>/<Column>]` |
| Child | `{"kind": "table", "elementId"}` | parent's name |

- Fetch a data model's elements with `GET /v2/dataModels/{id}/spec`. A workbook
  table may share its DM element's name.
- Custom SQL columns must be listed explicitly; output names must be unique.
- After replacing a chart's columns, bare `[Col]` resolves only to the chart's
  own columns; qualify as `[Source/Col]`. A column named X with formula `[X]`
  references itself.
- KPI formulas should be qualified `[Source/Col]`.
- Every column `id` must be unique within an element (watch truncation
  collisions).
- Data-model elements can fan out (a header amount repeated per line). Check a
  total against SQL.

## Rollup and Lookup

- `Rollup(Sum([Child/x]), [Key], [Child/Key])` works across tables, including
  over input tables. Wrap in `Coalesce(…, 0)`.
- A constant key (`"All" = 1`) gives a grand total. For a one-row table, group
  on a constant key and read at that grouping; a `RowNumber() = 1` filter
  compiles to a window over the whole base table and is slow.
- A global "as of" value: one-row grouped element (`Max(date)`), then
  `Lookup([ASOF/As Of], "all", [ASOF/K])`. An aggregate in an UNGROUPED column
  evaluates per row.
- Latest row per key: `Rollup(Max(date))` plus a two-key Lookup on a composite
  `"id|date"` key.
- `Lookup` keys must be the same type; `Text()` numbers before concatenating.
- A filter on a child table also restricts a Rollup from that child into its
  parent. Filter the chart instead.
- A Lookup into another custom-SQL table inlines that SQL into the query, so
  big lookups can blow Snowflake's 1 MB statement limit. Bake the joined field
  into the SQL.
- A Lookup into a FILTERED table built on an input table was very slow (70 s);
  a Lookup straight into the input table on a composite-key column took ~7 s.
- On RLS-wrapped (user-attribute) SQL sources, Rollup from a child to other sources
  has returned null for every row; compute those scorecards in SQL.

## Functions: what exists

- Missing or broken: `Length()`, `Null()`, `Or()` (use the `or` operator),
  `NumberFormat(x, ",.0f")` ("Argument 2 invalid"), `Text(x, fmt)` (one
  argument only), `Date(y, m, d)` (wrong; use `MakeDate`).
- `DateFormat` doesn't support `%-d`, `%-m`, `%-I` (prints them literally); build
  with `Text(Day())` / `Mod(Hour(), 12)`. Column FORMAT strings do support them.
- `Text(float)` prints long decimals and `Text(Round(x))` prints `73.000`; use
  `Text(Int(x))`.
- `Rank()` is ascending by default: `Rank([x], "desc")`.
- In a descending sort a null ranks above every number; `Coalesce` the rank
  input.
- `Round(x, If(...))` is invalid; the digits must be constant.
- `&` treats null as `""`.
- Work fine: `PercentileCont`, `Median`, `AvgIf`, `SumIf`, `CountIf`, `MaxIf`,
  `Log`, `Exp`, `PercentOfTotal`, `GrandTotal(<aggregate>)`, `Switch`.
- `SumIf` with no matches shows "null" on a KPI; wrap in `Coalesce`.
- Compound returns: `Exp(Sum(Ln(1 + r))) - 1`.
- Controls are not visible inside input-table formulas (`Unknown column`); put
  control-driven math in a normal table.

## SQL dialect traps

- Snowflake: `VALUES` caps at 16,384 rows (use `UNION ALL` chunks); statements
  cap at 1 MB; `AVG(...) FILTER (WHERE ...)` is rejected; `GET(array, idx)`
  returns NULL for a FLOAT index (cast `::INT`); `ON` as an alias is reserved.
- BigQuery: `NEW` and `RANGE` are reserved aliases.
- Databricks: `''` inside a string literal is NOT an escaped quote (adjacent literals concatenate:
  `'Christie''s'` → `Christies`); escape with a backslash or use ’.
- Databricks: `element_at(array(...), NULL)` surfaces as "Received invalid UTF-8
  data from your warehouse"; guard with `CASE WHEN idx IS NULL`.
- Some service accounts can't read every schema; compile checks don't catch
  missing grants. Stick to schemas existing sources already read.
- Cortex `CallText` fails on some connections ("unknown model"), and Claude
  models fail there; `CORTEX.COMPLETE` in SQL and Sigma agents work. Have a
  rule-based `{{ }}` narrative ready as a fallback.

## Performance

- **Don't ship synthetic data as inline `VALUES` SQL past a few hundred rows.** Sigma inlines a source's full SQL into every dependent element's query. On one build (2026-12-21), 4.6k rows as 0.8 MB of VALUES made each query about 100 KB (4.2 MB per full load), and the workbook crawled while Snowflake compiled literals. Load the same SQL once with `CREATE TABLE … AS <sql>` into a demo schema, grant the connection's role USAGE + SELECT, and make the source `SELECT * FROM <table>`. Column names stay the same, so no formula changes; queries dropped to about 2.6 KB. (The `new-demo` kit freezes generated SQL as inline rows: fine at several hundred rows, where 730 added 0–2 s. Use a table above that.)

- Generator SQL that uses `CURRENT_DATE` is never cached (~27 s per query). For
  demos, bake to static data with offsets from `CURRENT_DATE`, each derived table
  a child of the baked base.
- A `VALUES` list of ~170k literals cost ~12 s of COMPILE per query. Pack rows
  into ~50 long string literals (records `;`, fields `,`) and unpack with
  `LATERAL SPLIT_TO_TABLE` + `SPLIT_PART` casts (Databricks:
  `explode(split())`). Encode categoricals as int codes decoded with
  `GET(ARRAY_CONSTRUCT(...))`.
- Iterative ML in SQL times out the 120 s resolve on save. Train offline and
  score in SQL (logistic regression = one expression, random forest = a
  leaf-bounds table join, k-means = nearest centroid).
- Redshift: multiple `COUNT(DISTINCT)` is the expensive part; group once, then
  count.
- Control-driven "in scope" filters are pruned from SQL when controls are at
  defaults.
- Materialisation schedules can be listed via API but only created in the UI.

## Row-level security

- Wrap each SQL source:
  `SELECT * FROM (<sql>) WHERE {{system::CurrentUserAttributeText::attr}} = 'ALL' OR COL = {{system::CurrentUserAttributeText::attr}}` (the token renders as a quoted literal; `{{#raw}}` is rejected on some orgs since Dec 2026).
  Give the attribute a default of `ALL` so editors see everything. RLS in SQL
  keeps drill-down working (a filter-column approach broke it).
- `CurrentUserAttributeText(...)` in a text formula with no table reference can
  render "null"; derive labels from the RLS'd source instead.
- Agent answers respect RLS in embeds.
- A new attribute can still fail verify with "User attribute `x` not found" for SQL
  text verified before the attribute existed: the result is cached per exact
  statement. Change the text (add a `/* comment */`) to clear it.
- User attribute API: `POST /v2/user-attributes {name, description,
  defaultValue: {type: "string", val}}`; assign with
  `POST /v2/user-attributes/{id}/users {assignments: [{userId, value}]}`.

- Snowflake: `LATERAL (SELECT ... FROM TABLE(GENERATOR(...)))` inside a Sigma SQL source fails with
  "Unsupported subquery type cannot be evaluated"; use a plain `CROSS JOIN` to the generator. Packing
  thousands of entities as fixed-width base-36 records in a few string literals (SUBSTR + POSITION decode) and
  regenerating monthly rows with HASH-based noise keeps a 55k-row synthetic source under ~150 KB of SQL.

## Cross-connection maths in text (Azure prod, 2026-11-21)

- A text `{{ }}` formula CAN mix two connections (e.g. Snowflake data-model table + an input table on the Sample Database), but only against PLAIN tables. It renders a red `N/A` when either side is a derived table: a `Lookup` into an input-table child, or a workbook table that itself does a cross-table `Lookup`/filters (even `Count(a) + Count(b)` fails). Works: `SumIf`/`Count` on the input table or a child with only same-connection Rollups, mixed with a data-model table that has only plain columns.
- "Latest row per key" for such text: put `Is Latest = Coalesce([Set At] = Rollup(Max([IT/Set At]), [Key], <IT key expr>), False)` on the input-table child and read `SumIf([Log/Value], [Log/Key] = k and [Log/Is Latest])`.

- Line breaks in a text element's `{{formula}}`: `<br>` is not allowed inline HTML and a raw newline inside a `<span>` fails verify; use a `\n` escape inside the formula string, e.g. `ListAgg([T/Email], "\n")` renders one per line (2026-12-04).

- **`Text()` of a decimal keeps trailing zeros** (`Text([Pct])` → "5.000000",
  `Text(Round(x, 1))` → "7.300"). For whole numbers use `Text(Int(Round(x, 0)))`. For
  one decimal without a trailing ".0":
  `If(x < 0, "-", "") & If(Mod(Int(Round(Abs(x) * 10, 0)), 10) = 0, Text(Int(Round(Abs(x), 0))), Text(Int(Abs(x))) & "." & Text(Mod(Int(Round(Abs(x) * 10, 0)), 10)))`
  (tested: 7 → "7", 7.25 → "7.3", -2.5 → "-2.5", 7.96 → "8").

## Data models from code and Lookup gotchas (AWS prod, 2026-12-13)

- Create a data model with `POST /v2/dataModels/spec` body `{name, folderId, schemaVersion: 1, pages: [{id, name, elements}]}`
  (returns `dataModelId`); update with `PUT /v2/dataModels/{id}/spec`. Elements take `name`, `description`, `filters`, and
  Lookup / Rollup to each other by name, like workbook tables. Workbook and report tables read them with
  `{"kind": "data-model", "dataModelId", "elementId"}` and `[<DM element name>/<Column>]`.
- **`Lookup` returns blank when the key matches several rows with different values** (compiled SQL keeps a value only if all
  matches agree). Use `Rollup(Count(...)) > 0` for "has any", and Lookup only on unique keys. Multi-key Lookup and Rollup
  work: `Lookup([T/x], [k1], [T/k1], [k2], [T/k2])`.
- Warehouse-table filters: a `kind: "range"` filter is rejected as "Invalid kind: table"; use a boolean Keep column +
  list exclude [False]. Columns are `[<table>/<Title Case>]`, e.g. `[orders/Order Id]`.
- `Rank([id])` in a child table with a keep filter ranks only the filtered rows (e.g. order number per customer); a report
  element filtered by controls behaves the same.
- No number-format function: build fixed-decimal text with Round/Int/Mod and pad with `Right(Concat("000", Text(...)), d)`.
- A union's source elements need every matched column; give a constants element typed nulls (`Text(Null)`, `Number(Null)`,
  `Date(Null)`) and reference `[Union of N Sources/<col>]`.

- Text concatenation with a number column (`[Model Year] & " " & [Make]`) worked in CSV export but errored in the page PNG
  render ("Reference to errored column"), and every child column that referenced it errored too. Wrap numbers in `Text()`. (staging, 2026-12-17)
- In text bodies, `**LABEL  **` (bold with trailing spaces inside the markers) renders the asterisks literally; put spaces outside: `**LABEL**  `.
