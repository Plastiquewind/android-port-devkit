# android-port-devkit: notes for agents

The development kit for Android ARM64 ports of statically recompiled 32-bit and 64-bit Windows Direct3D 9 games: a
Claude Code plugin (`plugin/`), the shared documentation (`docs/ARCHITECTURE.md`, `docs/PITFALLS.md`), and the six
shared repositories under `ext/` as git submodules, each with its own `CLAUDE.md`. Start with
[README.md](README.md).

## Layout

- `.claude-plugin/marketplace.json`: this repository as a plugin marketplace; it lists `plugin/`.
- `plugin/.claude-plugin/plugin.json`, `plugin/skills/<name>/SKILL.md` and `plugin/agents/<name>.md`: the plugin.
  Its install copies only `plugin/`, so keep everything a skill or agent needs inside it.
- `plugin/agents/`: subagents, each with its model pinned in the frontmatter (`model: haiku|sonnet|opus`). The
  `orchestrate` skill says which work goes to which agent and model; change the two together.
- `plugin/skills/go-public/assets/` and `tools/github_files.py`: the issue forms, issue workflows, pull request template
  and labels of every port. After changing them, run `write` over all ports on the machine and commit in each.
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
- **Shared code changes go upstream.** `ext/<name>/` is a submodule: a fix is committed inside it, on a branch
  (`git -C ext/<name> switch main` first, a submodule starts on a detached HEAD), then the new pin is committed in the
  outer repository. Pushing the shared repository is the user's decision, and it goes before any pin that names the
  commit. Move a pin to the latest main with `git submodule update --remote ext/<name>` and commit it.
- **Shared changes reach every existing port.** Each port picks up a shared-repository change when it moves its
  pin. Skills that change shared code keep current behaviour by default (new behaviour is opted into from the game
  repository), never rename or remove what game repositories use without a migration path, and check the change
  in every port on the machine that holds the repository, not only the current one. The full rule is in each
  shared repository's `CLAUDE.md`; `try-changes` covers risky changes.
- English prose. Explain why a step matters instead of shouting MUST.

## Check

```powershell
claude plugin validate .                                 # the marketplace
claude plugin validate plugin/.claude-plugin/plugin.json # the plugin, and every skill's frontmatter
python -m unittest discover -s tests                     # the go-public skill's GitHub files, launcher-art's crop previews
```

Descriptions with a colon must be quoted in the YAML frontmatter, or the skill loads without metadata. Before
committing, search `plugin/` and `docs/` for names of games or ports that do not belong here.
