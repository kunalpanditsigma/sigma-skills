# Changelog

All notable changes to this project will be documented in this file.

## v0.5.0 - 2026-12-24

Adds `new-demo` and moves every skill to Sigma's current workbook and report endpoints.

### Added
- **`new-demo`** - Workflow and Python kit for building a customer demo from a customer name: pulls call transcripts from a warehouse copy of Gong, stops once for approval of the brief, scaffolds a working starter, freezes generated data as small inline tables with rolling dates, lints the spec offline, publishes without overwriting edits made in the UI, then compile-checks, times and screenshots the result.
- **`sigma-plugins`** - `templates/plugin/cdp.mjs` for checking animations in real time, plus patterns for hover animation and for placing a native element inside a plugin's layout.

### Changed
- **`sigma-pixel-perfect-report`** - Uses `POST /v2/reports` and `PUT /v2/reports/{id}/contents`, falling back to the retired `/spec` routes. Charts should be native elements rather than bars built from text. New notes on scatter and line charts, empty rates, conditional formats and passing control values by URL.
- **`sigma-workbook-field-notes`** - Current workbook endpoints, the input table house style, and new notes on audit logs, action guards, multi-select writes, agents (including Cortex Agents as tools), data models, Lookup and filters.
- **`sigma-embed-portal`** - Row-level security examples use `{{system::CurrentUserAttributeText::attr}}`, since some orgs now reject `{{#raw}}`.

## v0.4.0 - 2026-12-09

Adds `sigma-embed-portal`.

### Added
- **`sigma-embed-portal`** - Workflow, rules and a tested template for a branded host-app portal that embeds Sigma workbooks and reports. Includes a dependency-free Netlify signing function with personas, views and account-type gating in one config file; a front end with a persona switcher, sidebar navigation, a JWT inspector and a demo sign-in that collects no credentials; references for JWT claims and URL parameters, user-attribute row-level security in SQL, teams and grants, and deploy/QA; and scripts for local preview, pushing env vars, and headless screenshots. Drawn from six portals built in October and November 2026.

### Changed
- **`sigma-workbook-field-notes`** - The embedding notes now point to `sigma-embed-portal` for the full recipe.

## v0.3.0 - 2026-11-10

Adds `sigma-plugins`.

### Added
- **`sigma-plugins`** - Workflow, rules, a tested single-file starter template (`templates/plugin/`), a local test harness with click testing, wiring reference (hosting, registration, spec binding, feed tables), and a catalogue of 12 plugin patterns built between September and November 2026.

### Changed
- **`sigma-workbook-field-notes`** - Plugin notes moved to `sigma-plugins`. The hidden Data page now gets one tab per category (several tables each) rather than one per table, and every tabbed container stretches its tabs with `tabBar: {"alignment": "justify"}`.

## v0.2.1 - 2026-11-07

Renamed the repository and plugin to `sigma-skills`, since it now holds more than the report skill.

### Changed
- Repository renamed from `sigma-pixel-perfect-report-skills` to `sigma-skills` (GitHub redirects the old URL). Install with `/plugin install sigma-skills@sigma-skills`.

## v0.2.0 - 2026-11-07

Adds `sigma-workbook-field-notes`.

### Added
- **`sigma-workbook-field-notes`** - Field-tested rules for building and editing Sigma workbooks from code, collected over about 30 builds on staging and AWS, GCP and Azure production orgs. Covers house defaults (read the live spec before editing, drill-down columns on every element, a tabbed Data page, hidden form headers), the gotchas that break builds most often, and references for spec shapes, formulas and sources, data apps, plugins, and API/QA.

## v0.1.0 - 2026-11-07

First release of the `sigma-pixel-perfect-report` skill.

### Added
- **`sigma-pixel-perfect-report`** - Build multi-page, print-quality reports with `POST /v2/reports/spec`: absolute layout, measured palettes, dot leaders, and ruled ledger totals. Output is a PDF.
- **`sigma-pixel-perfect-report`** - Design selection from a gallery of 456 annual reports (1937–2024), from the user's own PDF or brand spec, or chosen by the agent.
- **`sigma-pixel-perfect-report`** - `reference/measuring.md` and `reference/renderer-constraints.md` for measuring a source design and working within the report renderer's limits, updated with findings from client builds through November 2026: KPI anchors, integer font sizes, bound-table font size, column widths and row heights, chart colour order, page-width overflow, and the 7 MiB spec cap.
- **`sigma-pixel-perfect-report`** - `reference/live-data.md`: source kinds, one-row "facts" sources read with `{{ formula }}` text, right-aligning live numbers, live text bars, the as-of-week pattern, and per-recipient controls.
- **`sigma-pixel-perfect-report`** - `reference/delivery.md`: PDF export, one PDF per recipient with export `parameters`, 16:9 slide reports and PowerPoint packaging.
- **`sigma-pixel-perfect-report`** - Scripts for the Sigma API, warehouse queries, rasterizing, template derivation, and the `reportkit.py` spec builder, plus `motorola-1967` and `cummins-1989` templates and a scaffold. Org settings come from a per-org env file, and the token cache is per env file.
