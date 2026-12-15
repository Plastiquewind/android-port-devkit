---
name: analyze-and-lift
description: "Find the functions of a 32-bit Windows game's executable and DLLs with pcrecomp and the x86-recomp-lifter discovery aids, pin the modules in config/modules.json, write the game's lift driver around lift_game, lift to generated/ and write the PE tables, so android-port-build can compile the game; for a 64-bit (PE32+) game, catalog64 and generate64 instead, checked with difftest64. Use whenever the user wants to analyse a game's binaries, lift or re-lift modules, add a DLL to the lift, write or fix a lift driver, chase 'unresolved guest control-flow target' misses with seeds, or asks what goes into config/modules.json."
---

# Analyse and lift

Paths are relative to the game repository. `T = ext/x86-recomp-lifter/reference/pcrecomp/tools` (the vendored,
hash-pinned pcrecomp fork). The analysis and the lifted C are derived from the user's own copy of the game: they go
to `analysis/`, `game_pc/` and `generated/`, which stay gitignored and never get published.

Long steps (disassembly about an hour for a large executable, call-protocol analysis about 15 minutes) run in the
background.

A game's first lift and first device run, until it reaches its menu, is the phase where the model matters most:
suggest an Opus main session, and hand lookups and device passes to the `port-scout` and `device-runner` subagents
(the `orchestrate` skill). Re-lifts of a port that already plays fit Sonnet.

## 1. Inputs

- Every image the game loads that is not a Windows system DLL the host answers: the executable, its own DLLs,
  middleware DLLs, and old MSVC runtimes it imports (`msvcr*.dll` / `msvcp*.dll`, usually from `C:\Windows\WinSxS`).
- A packed or DRM-wrapped executable (SteamStub and similar) must be unpacked from the user's own copy first
  (Steamless for SteamStub); keep the result under `game_pc/`.
- DLLs that share a preferred base cannot all sit there: give each a private base and rebase a copy with the
  lifter's `pe_rebase.py` (`rebase_image(raw, base)`; it relocates without touching imports). A lifted DLL must run at
  the base it was lifted at.

## 2. Find the functions

For the executable:

```powershell
$E = "game_pc/<game>.exe"
python $T/pe/pe_analyze.py $E --json analysis/pe_analysis.json
python $T/cpp/rtti.py $E -o analysis/rtti.json
python $T/cpp/vtable_scan.py $E -o analysis/vtables.json
python $T/disasm/disasm32.py $E -o analysis/functions.json > analysis/disasm32.log
python ext/x86-recomp-lifter/tools/augment_catalog.py $E analysis/functions.json analysis/vtables.json -o analysis/functions_aug.json
python ext/x86-recomp-lifter/tools/gap_seeds.py $E analysis/functions_aug.json -o analysis/seeds_gaps.json
```

- `augment_catalog.py` adds vtable slot targets that look like real function starts.
- `gap_seeds.py` seeds starts in code no scan reached (int3/nop padding followed by decodable code).
- For each DLL, `disasm32.py` alone is usually enough (`analysis/<group>/<name>_functions.json`).
- `disasm32.py` needs several GB of memory on a large executable; run one at a time.

## 3. Pin the modules: `config/modules.json`

One entry per lifted image:

```json
{"name": "game", "file": "Game.exe", "sha256": "<of the original file>", "base": "0x400000", "exe": true,
 "path": "Game.exe", "source": "unpacked"}
```

`name` is the folder under `generated/`, `file` the name the game imports it by, `base` where it is lifted and
loaded (the private base for rebased DLLs), `exe` true for exactly one module, `path` where it sits in the
installation. Optional `jump_tables` (`address`, `first_index`, `count`, `sha256`) declare switch tables the decoder
cannot bound itself. The hashes are the contract: the driver refuses any file that differs, so a game update means
new hashes on purpose and a lift that differs from the tested one.

## 4. Catalogs

Write `config/<module>.functions.json` from the analysis: `{"functions": [{"address": ...}], "extents": [[lo, hi], ...]}`.
Take disasm32's starts but not its `entry_kind: "alias"` rows (they sit inside other bodies), add every
`analysis/seeds_*.json` (JSON lists of addresses), and drop starts that fall inside the image's data directories
(old MSVC linkers keep export and import tables in `.text`, and they decode as giant junk functions). The extents
tell the driver which addresses are known code.

## 5. The lift driver

Each game keeps its own small driver in `tools/` (it knows the game's inputs). Its shape, per module:

1. `prepare`: read the original, check its SHA-256 against `modules.json`, check PE32/i386, rebase to `base` if
   needed (and check that rebasing back gives the original bytes), verify declared jump tables, write the image to
   `generated/input/<file>`.
2. Metadata roots: export entries, relocated pointers from non-code sections into code, SafeSEH handlers. Drop
   roots outside known code (extents) or the decoder lifts data.
3. `lift_game.collect_functions(binary, [], (), label=..., compact=True, pointer_entries=roots | catalog_starts,
   jump_tables=...)` returns `info, imports, decoder, functions, rejected`. Add delay-import names to `imports`.
4. `lift_game.emit_functions(generated/<name>, imports, decoder, functions, label=..., header_name="functions.h",
   chunk_prefix="functions")`; write its report plus `status: "GENERATED"`, the hashes, `rejected_entries` and
   `dispatch_entries` to `generated/<name>/report.json`.
5. After all modules: `lift_game.emit_dispatch(generated/dispatch.c, entries, headers)` and
   `generated/modules.inc`, one line per module: `{"<file>", "<file>", <base>u, <exe 0/1>, 0},`.

Give the driver `--module <name>` (repeatable) and `--function 0x...` (with exactly one `--module`) for targeted
regeneration; the `relift-function` skill describes the latter.

```powershell
python tools/<driver>.py                     # all modules
python tools/<driver>.py --module <name>     # one module again
python ext/android-port-build/tools/make_pe_tables.py   # android/game/pe_tables.inc, after every lift
python ext/x86-recomp-lifter/tools/audit_traps.py        # explicit traps left in generated C
```

`rejected_entries` lists catalog starts the bounded decoder refused; a few are normal (data mistaken for code), many
in one region mean the catalog is wrong there.

## 6. Build and the whole-program passes

`python ext/android-port-build/tools/build_apk.py`. On a plain build of `generated/`, `build_android.py` applies the
masked call protocol and the x87 locals plan; if `build/call-protocol-v2/summary.json` or `x87-v3.json` is
missing, it runs `call_protocol.py` / `x87_locals.py` first (about 15 minutes each). Both carry the `edition` tag of
`android/game/build.json`. The build does not compare them with the generated bodies: after a re-lift that changes
bodies, delete both files so they are made again, or build with `--no-call-protocol` while testing.

Bodies longer than `optnone_lines[<module>]` / `optnone_default` lines are compiled without optimisation (clang
takes hours on some giants); they go into their own `<source>_giants.c` so the rest of their file keeps inlining.

## 7. Misses at run time

A start the analysis missed shows in the host log as an unresolved guest control-flow target (a lift trap with the
guest address). Confirm the address is a real function start in a disassembler, add it to an
`analysis/seeds_<topic>.json`, re-run the catalog step and lift that module again. Fix the cause (a missing vtable,
a jump table) rather than seeding one address at a time when many cluster together.

## 8. 64-bit games

An x86-64 (PE32+) game takes a different route, described in `docs/ARCHITECTURE.md` of the devkit under "64-bit
games": no `lift_game`, no PE tables and no whole-program passes. The game's driver, per image:

```powershell
python ext/x86-recomp-lifter/tools/catalog64.py game_pc/<File>.dll analysis/<module>.catalog
python $T/lift/generate64.py game_pc/<File>.dll analysis/<module>.catalog generated/<module> --hle-base 0x<range>
```

1. Rebase the original to the module's private base first, with `pe_rebase.rebase_image(raw, base)`. 64-bit DLLs
   usually share one preferred base. Check that rebasing back reproduces the original, and write the copy to `game_pc/`.
2. Give each module its own 64 KiB range of import sentinels (`--hle-base`). The host tells whose import a sentinel is
   by its range.
3. Record the module in `config/modules.json`: `name`, `file`, `sha256`, `size` and `crc32` of the original, `base`,
   `hle_base`, `exe`, `path` (below the game folder, such as `bin\File.dll`), and `rebased_sha256`.
4. Write `generated/modules64.inc`, one `MODULE64(<id>, "<File>.dll", <base>u, <hle_base>u, <imports>, <exe 0/1>)`
   line per module and then one `MODULE64_FILE(<id>, <path as a C string>, <size>u, 0x<crc32>u)` line per module. Take
   `<imports>` from `generated/<module>/recomp_meta.json`. The id is the folder name with `-` turned into `_`. The
   host loads each image from the player's installation at that path, refuses a file of another size or CRC-32 and
   rebases it in memory, so nothing rebased is copied to the device.

A game's own DLL that the engine imports, such as a movie decoder, is lifted like any other module.

Check the lift against the real CPU, needs Visual Studio:

```powershell
python $T/lift/difftest64.py game_pc/<File>.dll analysis/<module>.catalog
python $T/lift/difftest64.py game_pc/<File>.dll analysis/<module>.catalog --clang <path to clang.exe>
```

The first run builds with cl and tests the scalar bodies of `cpu64.h`. The second tests the vector bodies that the
ARM64 build uses. `--only mn1,mn2` limits the run to the mnemonics you changed. Build with `build_android64.py` and
`build_apk.py --host64` (`docs/ARCHITECTURE.md`).
