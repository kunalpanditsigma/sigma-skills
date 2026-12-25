> **Endpoints moved (Dec 2026).** `/v2/workbooks/spec` and `/spec/verify` now 404 with a generic "An error has occurred" (looks like an outage, isn't). Use: read `GET /v2/workbooks/{id}?includeContents=true` (`contents` = the old `document`, plus `documentVersion`); validate `POST /v2/workbooks` with `{"dryRun": true, "folderId", "name", "contents"}`; create `POST /v2/workbooks` with `contents`; update `PUT /v2/workbooks/{id}/contents` with `{"contents", "documentVersion"}` (stale version fails). Dry run warns that sidebar-panel elements "overlap" page elements: harmless.
> `DateFormat()` in formulas doesn't support `%-d` (renders literally); use `Text(Day(x))`. Column formatString `%-d` still works.

# Spec shape (live API, Oct–Nov 2026)

## Document

```json
{"name": "...", "folderId": "<uuid, required>",
 "document": {"kind": "workbook", "schemaVersion": 1,
   "pages": [{"id": "pov", "name": "Overview", "visibility": "..."}],
   "elements": [...],
   "layout": "<Page ...> ... </Page>",
   "settings": {"theme": {"name": "Light", "overrides": {...}}}}}
```

- Elements are top-level in `document.elements`, not per page.
- Page ids share a namespace with element ids: a page `phl` next to an element `phl` fails verify with
  `Duplicate id`.
- Layout tags: `<Container>` / `<Element>` (not `GridContainer` /
  `LayoutElement`); `<TabbedContainer>` / `<Tab>` work, including inside an
  overlay page. Elements inside a `<Tab>` keep their ids.
- Grid layout uses `gridColumn` / `gridRow`. Page `gridTemplateColumns` is
  normalised to 24 server-side; design on 24 columns.
- `POST` returns YAML unless you send `Accept: application/json` (same for GET).
- Errors name the element (`document.elements[N]: Invalid kind`) but not the
  key. Bisect by dropping keys from element N.
- A ~3 MB spec POSTs fine.

## Charts

- `xAxis: {"columnId": id, "sort": {"by": id, "direction": "descending"}}`
- `yAxis: {"columnIds": [id, ...]}`; combo: `[{"columnId": id, "type": "line"}]`
  (`"bar"` / `"line"`, not `"column"`). `seriesLineAreaStyle` is rejected; line
  dash is global, not per series.
- `orientation: "horizontal"` for horizontal bars (diverging negatives work).
- `stacking`: `"none" | "stacked" | "normalized"`; default is stacked, so set
  `"none"` for grouped bars. A category-coloured single series with `"none"`
  leaves gaps; use `"stacked"`. `stacking` has been seen dropped on round trip.
- Colour: `{"by": "category", "column": id, "scheme": [...]}` or
  `{"by": "single", "value": hex}`. `{"by": "series"}` is invalid. Category
  colours are assigned in SORTED order of the categories present, so build the
  scheme from the values actually shown, alphabetically. A constant colour
  column shows up as "Series" in underlying data.
- Axis range: `"scale": {"type": "linear", "domain": {"min": .., "max": ..}}`
  (plain `min`/`max` are dropped); non-zero baseline:
  `yAxis.format.scale: {"type": "linear", "zero": false}`.
- `kpi-chart` value is `{"columnId": id}`, but `donut-chart` / `pie-chart`
  `value` and `color` use `{"id": id}`.
- One column can't sit on two channels (2026-12-02 staging): `xAxis` and `color` on the same column id fails verify ("referenced from both 'xAxis' and 'color'"). Add a duplicate column for colour.
- `waterfall-chart` works (auto End bar; order via a `Min(order)` column). A big
  base bar hides small deltas; show deltas only.
- Line charts draw null months as 0; null the value, filter the rows, or use
  bars.
- `scatter-chart` works. Chart filter kind `"range"` is rejected.
- Vertical bars rotate even short labels; prefer horizontal. Or keep them flat: `xAxis.format.labels.labelAngle: 0` (round-trips, verified staging 2026-12-01; -45 also works).

## KPIs

- `kpi-chart` `layout` key is rejected on workbooks; `description` is rejected
  (no KPI tooltips via spec); text-align keys are dropped.
- Give a KPI about 5 grid rows or the delta badge clips.
- Format `",.0f"` can render `2.682` (period separator); use `",d"` or no format.
- The comparison column's name becomes the "vs …" label on the delta; keep it
  short ("prior month") or it truncates.
- `comparison.labelColor` sets the "vs …" text colour (default grey is
  unreadable on dark bands); `colorGood`/`colorBad` only colour the delta.

## Text

- Markdown headings `#`–`###` only (`####` rejected); no `<br>`; inline HTML only
  `<u> <sub> <sup> <span> <a>`. Bold is `**…**`, not `<b>`.
- `<span style>` allows only `color`, `background-color`, `font-size`,
  `font-family`. A blank line inside a `<span>` is rejected (unclosed span):
  one span per paragraph.
- A single `\n` doesn't break lines; use `\n\n`.
- Adjacent `**…**` spans can render a literal `****`; keep one bold span per
  line. `**LABEL  **` (trailing spaces inside) round-trips as escaped `\*\*`.
- `**` inside a `{{formula}}` string prints literally.
- A literal `{{` in a body (showing SQL, say) gives a masked 500; escape as
  `&#123;` / `&#125;`.
- `verticalAlign: "center"` (not `"middle"`).
- Markdown tables don't render.
- Text formulas can read hidden-page tables, and text is the only place
  cross-connection references work. A formula referencing an unset control
  shows "Select control value".

## Containers, panels, navigation

- Container `style.padding` must be `"none"` or omitted; `"none"` plus
  `borderColor` / `borderWidth` is rejected.
- Container background image: `{"source": {"kind": "url", "url": ...}, "style": ...}`;
  data URIs work for images.
- Formula-driven colours are rejected everywhere (control background, button
  fill, container background).
- **Staging regression 2026-12-03:** any `tabbed-container` (even a 2-tab probe) makes verify/POST/PUT return a masked 500 `service_error`; the same spec without tabs verifies. Bisect a masked 500 by swapping element kinds, not by dropping pages (dropped references return validation errors first and hide the 500).
- `tabbed-container` `tabBar: {"alignment": "justify"}` stretches tabs across the container (verified GCP prod 2026-11-09, set in the UI and round-trips); `"center"` also verifies; `"start"`/`"end"` are rejected; omit it for the default left alignment.
- Settings navigation: `{"pageHeader": ..., "pageSidebar": "enabled", "primary": "sidebar"}`;
  sidebar panel width `small|medium|large` (medium is the default and is omitted
  from GET, not dropped). Navigation `optionStyle.style` accepts only `"pill"`.
- Top page navigation: settings `{"pageHeader": "enabled", "pageSidebar": "disabled", "primary": "header"}`
  plus a `{"kind": "navigation", "mode": "auto", "optionStyle": {"style": "pill", "orientation":
  "horizontal", "textColor": hex, "selectedColor": hex}}` element placed in the header panel (a second
  header row works well, or one row after the title). Hidden pages are left out. Tabs pack left with
  fixed gaps by default; `"alignment": "justify"` (set in the UI) stretches them; `start`/`center`/`end` verify but are dropped. Verified on staging 2026-11-10; it shows in PNG exports.
  The selected option renders as a light-grey pill with dark bold text (`selectedColor` sets the text, not a fill),
  so it reads like a segmented control; match a plugin's segmented toggle rather than a dark chip (staging 2026-12-10).
- Custom mobile layout is UI-only (2026-11-11): page keys like `mobileLayout` are dropped and `<MobilePage>` or a
  `mobileLayout` attribute on `<Page>` is rejected ("Expecting LayoutXmlWireCodecInner"). Sigma auto-stacks pages
  full-width in layout order on phones, so for a phone view build a single-column page (full-width rows, 2-up KPIs).
- Empty page grid rows keep their height (they don't collapse): shrinking an element without shifting everything below leaves a visible gap. Renumber rows (drop rows no top-level element covers) after resizing. Verified staging 2026-11-19.
- Panels don't appear in page PNG exports. Embeds show the sidebar panel, so
  remove it for a portal that has its own navigation.

## Themes

`settings.theme.overrides`:
- `colors: {text, highlight (accent), surface, darkMode: "shown" | "hidden"}`
- `colorOverrides`: per-token hex (`backgroundCanvas`, `elementBackground`,
  `primary`, `success`, `warning`, `danger`, `surface`, `text`, `inputBorder`,
  `border`)
  **Renamed 2026-11-17 (staging):** verify now rejects `backgroundCanvas` (use `baseCanvasSurface`) and `primary` (use
  `accentFill`) with "Unsupported color tokens"; reports too (reportkit patched).
- `categoricalScheme: [hex, ...]`, `sequentialScheme`, `borderRadius:
  "square" | "round" | "pill"`, `hasCards`, `pageWidth`, `fonts`
- For a dark canvas set `darkMode: "shown"` plus canvas and element colours, or
  axis labels render dark on dark.
- Web fonts like Inter, Roboto, Roboto Condensed are accepted. Less common Google fonts (Onest, 2026-11-13) are
  stored and round-trip but don't render in PNG exports; fall back to Inter.

## Controls

- Single-select list default: `"value": "FY26"`. `"values": [...]` is silently
  dropped.
- Control `source` must be a table, not a chart. Controls only filter elements
  on the same page.
- Number and slider controls are rejected (still true Nov 2026); `number-range`
  works. For free numeric entry use a `text` control (`mode: "equals"`,
  `showOperators: false`, `value: "0"`) and parse with
  `Coalesce(Number(Replace(Trim([C]), "%", "")), 0)`. Unknown keys are
  silently dropped on PUT, so probe by GET round-trip.
- A segmented control shows at most 7 options in PNG renders.
- Control styling: only `style.backgroundColor` / `borderColor` survive;
  per-option colours, selected/accent colours and `includeNulls` are dropped.
  Emoji in option labels do render (useful for 🟢/🟡/🔴 status choices).
- `set-control-value` from a NUMBER column into a TEXT control fails at click
  time ("Invalid column type"), and compile checks don't catch it. Add a hidden
  `Text()` twin column.
- When a control is deleted (often in the UI), grep every formula for
  `[controlId]`; dangling references cascade errors across the workbook.

## Tables and pivots

- **Boolean element filters (Azure prod, 2026-11-18):** a list filter `{kind: "list", mode: "include", values: [True]}` (with or without `mode`, `["true"]`, `[1]`)
  verifies and PUTs fine but is silently DROPPED on save, so the element shows every row. Only `{kind: "list", mode: "exclude", values: [False]}`
  survives; wrap the flag in `Coalesce(<expr>, False)` so nulls are excluded too. GET the spec back to confirm filters stuck.
  On a **data model** (AWS prod, 2026-12-14) include `[True]` did stick and filtered correctly, but clicking the filter in the UI
  showed "Invalid filter"; exclude `[False, null]` also shows "Invalid filter"; exclude `[False]` is valid but leaves Null ticked,
  and `nullValues: "hidden"` on a data model element filter is silently dropped. For a clean user-facing filter use a TEXT flag
  (`If(<cond>, "Yes", "No")`) with list include `["Yes"]`: valid, only Yes ticked.
- `Date()` takes one argument (`Date("2024-06-01")`); `Date(2024, 6, 1)` fails at query time ("Date expected 1 argument, got 3"), not at verify.
- Grouped tables reject a top-level `sort`; sort goes inside
  `groupings[i].sort`. Top-level `sort: [{columnId, direction}]` works on
  ungrouped tables.
- Columns left out of `order` are appended, not hidden. Use `hidden: true`.
- A non-grouped extra column in a grouped table expands detail rows; put such
  filters in a child element.
- A text pivot (`Max([text])` values, e.g. team × day itinerary) compiles but its grand-total row/column shows arbitrary text; build the grid wide in SQL (one column per day) and show a plain table instead.
- Pivots: `rowsBy` / `columnsBy` are `[{columnId}]`; no key turns off grand
  totals; numeric conditional formats can fail type checks, and `between` is
  rejected, so use condition `"formula"`. Pivot subtotals sum stock metrics;
  use `SumIf(x, [Month] = Max([Month]))`.
- Conditional format `IsNotNull` only shades filled cells. For an always-on tint
  use condition `"formula"` with an always-true formula.
- Table `on-select` trigger is plain `"on-select"`.
- Conditional-format `style.fontColor` is dropped on round trip (2026-11-13, staging); a rule whose style was only
  `fontColor` comes back with an empty style and renders Sigma's default green fill. Use `backgroundColor`.
- `visibleAsSource` is rejected on workbooks.
- Conditional-format TEXT colour key is `style.color` (round-trips; `fontColor` is the one that's dropped). Always pair it with
  `backgroundColor`, or the rule renders a default green fill. (AWS prod, 2026-12-10)
- Scatter charts merge points that share an x value and colour (a drawn outline from points needs a unique tiny x offset
  per point). A row with NULL x/y keeps its category's colour slot and draws nothing: one NULL anchor row per category
  fixes the colour mapping whatever subset a filter leaves. Per-value colour keys (`categoryColors`, `mapping`…) don't
  round-trip. (2026-12-10)
