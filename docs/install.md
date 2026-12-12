# Install: all options


**Claude Code (plugin marketplace)**

```
/plugin marketplace add sjapi/any-building
/plugin install any-building@any-building
```

**Any agent that supports Agent Skills** (Claude Code, Codex, Cursor, ...)

```
npx skills add sjapi/any-building
```

**claude.ai** - zip the skill folder and upload it in Settings -> Capabilities -> Skills:

```
cd plugins/any-building/skills && zip -r any-building.zip any-building
```

(Claude.ai needs code execution with network access to OpenStreetMap, Wikimedia Commons and Esri for the fetch steps.)

**Requirements:** [uv](https://docs.astral.sh/uv/) (it fetches Python 3.10+ and the packages declared in each script).
Node.js is optional (Khronos glTF validator). No GPU or browser needed. Check with
`bash plugins/any-building/skills/any-building/scripts/check_env.sh`.

