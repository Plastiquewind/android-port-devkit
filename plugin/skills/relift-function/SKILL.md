---
name: relift-function
description: "Regenerate one or a few lifted function bodies (sub_XXXXXXXX) in generated/ after a lifter fix, a new jump table or a corrected function start, without re-lifting the whole module, and rebuild only what changed. Use whenever the user wants to re-lift, regenerate or refresh a specific function or address, check whether a lifter fix changes a body, or replace a body by hand-written native code through a game-layer wrap."
---

# Re-lift one function

The lifted C in `generated/` is output, never source: a wrong body is fixed in the lifter (`ext/x86-recomp-lifter`),
in the inputs (catalog, seeds, `jump_tables` in `config/modules.json`) or by a wrap in the game layer, and then
regenerated. Hand edits in `generated/` are lost on the next lift and break the report's hashes.

## 1. Decide what kind of change it is

| Situation | Do |
| --- | --- |
| The lifter emitted a wrong instruction form | Fix the lifter (with a test in `ext/x86-recomp-lifter/tests`), then regenerate the affected bodies |
| A body is cut short or a `switch` falls into a trap | Declare the jump table in `config/modules.json` (`address`, `first_index`, `count`, `sha256` of the table bytes), then regenerate |
| An address is reached but was never lifted | Not a re-lift: add a seed and lift the module again (`analyze-and-lift`) |
| The game's own code must behave differently on Android (fences, a hook, a faster native version) | A wrap in the game layer, below |

## 2. Regenerate

The game's lift driver offers targeted regeneration (it must already have lifted the whole module once):

```powershell
python tools/<driver>.py --module <name> --function 0x00ABC123 [--function 0x...]
```

What it does, and what to check if a driver lacks it: re-prepares the image and refuses if its hash differs from the
module's `report.json` (`image_sha256`); decodes the one entry with `lift_game.BoundedDisassembler` and emits it with
`emit_functions(..., additional_entries=<all dispatch entries>)`; replaces exactly that `void sub_XXXXXXXX(void) {`
body in its existing source file (the entry must already be in the module's dispatch); updates
`functions_containing_traps` and records the change under `targeted_regenerations` in `report.json`.

Then compare:

```powershell
git diff --no-index <copy of the old source> generated/<module>/<file>.c   # or keep a copy before regenerating
python ext/x86-recomp-lifter/tools/audit_traps.py
```

A lifter fix can change many bodies: if it touches an instruction form used widely, lift the whole module again
instead (`--module <name>`), then `python ext/android-port-build/tools/make_pe_tables.py`.

## 3. Rebuild

`build_android.py` caches objects by content, so only changed sources compile again. If the change alters which
registers or flags a body reads or writes, the masked call protocol summary (`build/call-protocol-v2/summary.json`)
and the x87 plan (`x87-v3.json`) no longer describe it; the build does not detect that. Delete both so the next
build makes them again (about 15 minutes each), or test first with `--no-call-protocol`:

```powershell
python ext/android-port-build/tools/build_android.py --shared --no-call-protocol --output build/android-test/lib<library>.so
python ext/android-port-build/tools/build_apk.py --library build/android-test/lib<library>.so
```

`build_android.py --protocol-check` makes a validation build that logs each call site whose callee changed a
register its summary keeps.

## 4. Replacing or wrapping a body from the game layer

To run native code around or instead of a lifted function, keep the lifted body and wrap it:

1. Add `"sub_XXXXXXXX": "<file>.c: what and why"` to `wraps` in `android/game/build.json`. The link uses
   `--wrap=sub_XXXXXXXX`: direct calls reach `__wrap_sub_XXXXXXXX`, which calls `__real_sub_XXXXXXXX`.
2. If callers can sit in the same translation unit as the body (same generated file), also list it in
   `same_unit_wraps`; `--wrap` only redirects undefined symbols, so the build rewrites those calls before compiling.
3. Write `void __wrap_sub_XXXXXXXX(void)` in a C file of `android/game/`, working on the guest registers
   (`g_eax`, `g_esp`, `MEM32(...)`) as the lifted body does, and call `__real_sub_XXXXXXXX()` where the original
   should run.
4. Indirect calls go through the dispatch table in `generated/dispatch.c`, a translation unit of its own, so its
   reference is redirected to the wrap as well. Confirm that the wrap runs with a one-time log line before relying on it.

Wraps belong to the game layer: never put a `sub_` name or `__wrap_` in the shared host (`check_host_generic.py`
fails on them).
