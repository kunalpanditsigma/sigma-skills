# Sigma report and workbook skills

Agent skills for [Sigma Computing](https://sigmacomputing.com). The same skill content runs in Claude Code, Cursor, OpenAI Codex, and Snowflake Cortex Code.

## Installation

### Claude Code

```
/plugin marketplace add https://github.com/kunalpanditsigma/sigma-skills.git
/plugin install sigma-skills@sigma-skills
```

### Cursor

Configure `.cursor-plugin/plugin.json` from this repo as a Cursor plugin source.

### OpenAI Codex

Codex auto-loads this `AGENTS.md` and the `skills/` directory from the repo root.

### Snowflake Cortex Code

Inside a Cortex Code session:

```
/skill add https://github.com/kunalpanditsigma/sigma-skills.git
```

To update to the latest version:

```
/skill sync
```

## Skills

Agents activate these automatically based on the user's request.

- **sigma-pixel-perfect-report** — Build a pixel-perfect, print-quality Sigma report (PDF) from code via `POST /v2/reports/spec`, styled after a chosen annual-report design.
- **sigma-workbook-field-notes** — Field-tested rules and API gotchas for building and editing Sigma workbooks, and data apps from code.
- **sigma-plugins** — Design, build, host, register and wire custom Sigma plugins, with a starter template and test harness.
- **sigma-embed-portal** — Build and deploy a branded portal that embeds Sigma with a server-signed JWT, personas that switch row-level security, and a JWT inspector.

See [`README.md`](./README.md) for full details.
