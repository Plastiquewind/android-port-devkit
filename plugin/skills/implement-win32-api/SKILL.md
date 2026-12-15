---
name: implement-win32-api
description: "Add or fix a Win32, COM, Direct3D 9, DirectInput, DirectSound, XInput or Winsock function in the android-win32-d3d9-host so a recompiled game gets the answer real Windows gives, with a C fixture test and, where behaviour is subtle, a Windows oracle script that records the real API's answers; keeping the host game-neutral (check_host_generic.py) and the host lock rules intact. Use whenever the log says 'unimplemented import', a shim returns the wrong thing, the user wants to implement or stub a Windows API, or a game-specific behaviour is about to be put into the host."
---

# Implement a Win32 API in the host

The host (`ext/android-win32-d3d9-host`) is shared by every port. Two rules shape every change:

- **Windows is the specification**, not what one game happens to need. A shim answers as Windows does: return
  value, last-error, output structures, side effects. Where the documentation is vague, an oracle run on real Windows
  decides.
- **The host names no game.** Anything game-specific (paths, registry values, DLL aliases, hidden files, text
  replacements, hooks, wraps of `sub_` functions) goes into the game layer (`android/game/`, declared in
  `port_game.h`). Comments may say which game showed a behaviour in the game's own repository, not in the shared one.

Every other port runs on the same host and gets the change when it moves its pin. A shim that now answers more like
Windows can still change what another game does, so build and test the change in every port on the machine that
holds the host, as the host's `CLAUDE.md` describes ("Existing ports run on this code").

## 1. Find the call

An unimplemented import logs `[void] unimplemented import <name> called from <guest function>` and traps. Note the
DLL and the name or ordinal, and what the game does with the result (read the lifted caller, see `triage-crash`).

## 2. Write the shim

Shims live in the host file of their DLL (`kernel32.c`, `user32.c`, `system.c` for advapi32's registry, `dsound.c`,
`dinput8.c`, `xinput.c`, `network.c`, ...; `win32_extra.c` for odd ones). They are registered by section-placed
descriptors made with the macros of `host/host.h`:

```c
#define K32 "kernel32.dll"
WINAPI_EXPORT(K32, GetTickCount, 0) { return void_tick_ms(); }     /* stdcall: pops nargs dwords */
CDECL_EXPORT("msvcrt.dll", name) { ... }                            /* cdecl: the caller pops */
WINAPI_EXPORT_AS(dll, symbol, "ExportName", ordinal, nargs) { ... }  /* by ordinal or another name */
RAW_EXPORT(dll, name) { ... }                                       /* manages registers and stack itself */
```

- Arguments: `ARG(i)` (32-bit stack slots). Guest memory: `MEM32(va)`, `GPTR(va)`; check readability for
  pointers the game may pass as null or bad (`void_vm_readable`).
- Strings: guest ANSI and UTF-16 helpers (`void_utf8_to_ga`, `void_utf8_to_gw`, and their inverses); write both A
  and W forms when Windows has both.
- Errors: `void_set_last_error(ERROR_..._)`; leave it unchanged on success where Windows does.
- Guest allocations: `void_galloc`; never hand host pointers to the guest (the guest is 32-bit).
- Logging: `void_log` for rare events; verbose-only (`void_verbose`) for anything per frame.

## 3. Threads and the host lock

Lifted code runs on many threads in parallel. Every shim runs inside a thunk gate that takes the host lock, unless it
is on the lock-free list in `core.c` (`void_thunk`): Sleep, critical sections, Interlocked*, TLS, timers, SetEvent,
waits, and every `DXVK::` COM method. Keep it that way unless the shim is hot and touches only thread-safe state:

- A shim that may block (waits, I/O that can stall, anything calling into the driver) must not hold the host lock
  while blocking, or every other shim call in the game stalls. Kernel objects have their own locks in `threads.c`.
- Lock order is Direct3D, then host. Code holding the host lock must not call into a Direct3D method that takes the
  Direct3D lock (`d3d9_dxvk.c` logs `[dxvk] ... waited with the host lock held` once when it happens).
- Shared state touched from lock-free shims needs atomics; a broadcast or futex wake per call is expensive at
  tens of thousands of calls a second (wake only when there are sleepers).
- `[gates]` lines in the log report the busiest gated shims and lock hold and wait times per shim: look there before
  moving a shim off the lock.

## 4. Test it

Host tests are C fixtures in `ext/android-win32-d3d9-host/tests/` that `#include` the production source and call the
shim through its descriptor (`void_shim_find(dll, name, 0)` and `void_call_guest(void_thunk(shim->fn, name), argc,
args, 1)`), asserting results, last-error and that `esp` is balanced. Pattern: `tests/test_registry.c`.

- Runners (`tests/test_*.py`) compile the fixture with the NDK's clang against the game's build objects and either
  run host-side or push to a device over adb (serial in `PORT_TEST_ANDROID`; they use `/data/local/tmp`, so check
  free space first and remove what they leave). `ext/android-port-build/tools/build_host_test.py` links a fixture
  with every object of the current build.
- **Windows oracle** (`tests/*_windows_oracle.py`): a Python ctypes script run on real Windows that calls the same API
  with the same inputs and writes what Windows answered to JSON; the C fixture asserts those answers. Oracles must
  be read-only or clean up exactly what they create (see `tests/registry_windows_oracle.py`: fixed allowlisted keys,
  no writes). Write one whenever behaviour is not obvious from the documentation: edge cases, error codes, wide vs
  narrow strings, odd flags.

## 5. Check generality and commit to the right repository

```powershell
python ext/android-win32-d3d9-host/tools/check_host_generic.py --word <game word> --word <engine data word>
```

It fails when host code (comments aside) contains `sub_XXXXXXXX`, `__wrap_`/`__real_`, the string values of the
game's `port_game.h`, its JNI prefix, or the given words. Also pass `--dir ext/android-port-native-libs/dxvk` when
the bridge changed.

The host is a git submodule. Commit host changes inside `ext/android-win32-d3d9-host/` (switch it to `main` first; a
submodule starts on a detached HEAD), with comments and test names that name no game or port, then commit the new pin
in the game repository separately from game changes. Pushing the host repository is the user's decision; ask, and
push it before any game commit whose pin names the host commit.
