# android-port-devkit: notes for agents

The development kit for Android ARM64 ports of statically recompiled 32-bit and 64-bit Windows Direct3D 9 games: a
Claude Code plugin (`plugin/`), the shared documentation (`docs/ARCHITECTURE.md`, `docs/PITFALLS.md`), and the six
shared repositories under `ext/` as squashed git subtrees, each with its own `CLAUDE.md`. Start with
[README.md](README.md).

## Layout

- `.claude-plugin/marketplace.json`: this repository as a plugin marketplace; it lists `plugin/`.
- `plugin/.claude-plugin/plugin.json` and `plugin/skills/<name>/SKILL.md`: the plugin. Its install copies only
  `plugin/`, so keep everything a skill needs inside it.
- `docs/`: game-neutral architecture and pitfalls.
- `ext/<name>/`: android-win32-d3d9-host, android-port-native-libs, x86-recomp-lifter, android-port-launcher,
  android-port-app, android-port-build.

## Rules

- **No game or port names.** The skills and docs are shared by every port. Write "the game", "the game's lift
  driver", `<package>`, `<library>`; take concrete names from the game repository at run time
  (`android/game/port_game.h`, `android/game/build.json`, `android/app/AndroidManifest.xml`). Examples use invented
  names. Engine and middleware names (UE3, Scaleform, Wwise, DXVK, Turnip) are fine.
- **Real commands only.** Every command and path in a skill or doc must exist in the shared repositories (or the
  template). When a tool there changes, change the skill and the docs with it.
- **Safety in the procedure.** Device steps keep the player's data (`adb install -r --no-incremental`, never
  uninstall, free space first); publishing steps (tags, pushes, releases, new repositories) ask the user first.
- **Shared code changes go upstream.** A fix under `ext/<name>/` is its own commit touching only that folder; sending
  it to its repository (`git subtree push --prefix ext/<name> <url> <branch>`) is the user's decision. Pull updates
  with `git subtree pull --prefix ext/<name> https://github.com/Plastiquewind/<name>.git main --squash`.
- English prose. Explain why a step matters instead of shouting MUST.

## Check

```powershell
claude plugin validate .                                 # the marketplace
claude plugin validate plugin/.claude-plugin/plugin.json # the plugin, and every skill's frontmatter
```

Descriptions with a colon must be quoted in the YAML frontmatter, or the skill loads without metadata. Before
committing, search `plugin/` and `docs/` for names of games or ports that do not belong here.
