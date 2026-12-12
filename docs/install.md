# Install: all options


**Claude Code (plugin marketplace)**

```
/plugin marketplace add sjapi/tiny-buildings
/plugin install tiny-buildings@tiny-buildings
```

**Any agent that supports Agent Skills** (Claude Code, Codex, Cursor, ...)

```
npx skills add sjapi/tiny-buildings
```

**claude.ai** - zip the skill folder and upload it in Settings -> Capabilities -> Skills:

```
cd plugins/tiny-buildings/skills && zip -r tiny-buildings.zip tiny-buildings
```

(Claude.ai needs code execution with network access to OpenStreetMap, Wikimedia Commons and Esri for the fetch steps.)

**Requirements:** [uv](https://docs.astral.sh/uv/) (it fetches Python 3.10+ and the packages declared in each script).
Node.js is optional (Khronos glTF validator). No GPU or browser needed. Check with
`bash plugins/tiny-buildings/skills/tiny-buildings/scripts/check_env.sh`.

