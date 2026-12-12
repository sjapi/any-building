# Install: all options

any-building works in any AI assistant that can run commands and look at pictures.
Pick yours below. Every option needs [uv](https://docs.astral.sh/uv/getting-started/installation/) installed once.

## Claude Code

```
/plugin marketplace add sjapi/any-building
/plugin install any-building@any-building
```

## Codex (OpenAI)

**Option A: as a plugin.** In your terminal:

```
codex plugin marketplace add sjapi/any-building
```

Then open Codex, type `/plugins`, install **any-building**, and start a new session.

**Option B: just the skill:**

```
npx skills add sjapi/any-building -a codex -g
```

**Turn on internet access.** Codex blocks the internet by default, and this skill needs it to look up the building.
Start Codex like this:

```
codex -c 'sandbox_workspace_write.network_access=true'
```

or add these two lines to `~/.codex/config.toml` once:

```
[sandbox_workspace_write]
network_access = true
```

## OpenCode

```
npx skills add sjapi/any-building -a opencode -g
```

OpenCode also picks up skills you already installed for Claude Code (`~/.claude/skills`). Choose a model that can see
images, so it can check its own renders.

## Several assistants at once

```
npx skills add sjapi/any-building -a claude-code codex opencode -g -y
```

`npx skills` also supports Cursor and many other assistants: run `npx skills add sjapi/any-building` and pick from the list.

## claude.ai

Zip the skill folder and upload it in Settings → Capabilities → Skills:

```
cd plugins/any-building/skills && zip -r any-building.zip any-building
```

claude.ai needs code execution with internet access to OpenStreetMap, Wikimedia Commons and Esri.

## Updating

New versions are listed in [CHANGELOG.md](../CHANGELOG.md).

- **Claude Code:** run `claude plugin marketplace update any-building`, then `claude plugin update any-building@any-building`,
  and restart Claude Code. (Or open `/plugin` inside Claude Code.)
- **Installed with `npx skills`** (Codex, OpenCode, Cursor, ...): run the same `npx skills add sjapi/any-building ...`
  command again to get the latest version.
- **Codex plugin:** open `/plugins` in Codex, update or reinstall **any-building**, then start a new session.

## Check your setup

```
bash plugins/any-building/skills/any-building/scripts/check_env.sh
```

It tells you what is missing and how to install it. Node.js is optional (an extra model checker). No GPU or browser needed.
