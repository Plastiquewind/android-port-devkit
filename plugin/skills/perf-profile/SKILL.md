---
name: perf-profile
description: "Measure and profile an Android port of a recompiled Windows Direct3D 9 game on a device and find where frame time goes: frame timing with measure_frames, CPU samples with profile_cpu (simpleperf with the build's symbols), host lock contention from the [gates] report, per-render-pass GPU time with gpu_passes and Turnip's MESA_GPU_TRACES, Turnip debug flags, and the PanVK switches on Mali GPUs; with thermal checks so numbers compare. Use whenever the user reports low fps, stutter, asks to profile, benchmark, compare two builds, says something 'feels slower', or wants to know whether the game is CPU- or GPU-bound."
---

# Profile a port on the device

Measurement on a handheld is noisy: thermals, the GPU governor, scenes that differ from one walk to the next. Decide
first what question the measurement answers, measure the same fixed scene for each build back to back, and record
the device state with every number.

Names (package, library, log file, APK) come from the game repository as listed in the `device-loop` skill. All
tools below take the device serial explicitly and never restart the app: start the game yourself (or ask the user),
get it to the scene, then measure.

```powershell
adb shell pidof <package>        # the game process (not :launcher, :probe or a crash-monitor process)
```

## 0. Is the device in a comparable state?

```powershell
adb shell cat /sys/class/kgsl/kgsl-3d0/devfreq/cur_freq /sys/class/kgsl/kgsl-3d0/devfreq/max_freq   # Adreno GPU clock
adb shell cat /sys/class/kgsl/kgsl-3d0/gpu_busy_percentage
adb shell "cat /sys/class/thermal/thermal_zone*/temp"
```

After long test sessions handhelds throttle (GPU below its maximum clock, CPU cores capped): a slower result then
says nothing about the build. Let it cool, or compare only runs made under the same conditions, one after the
other. Charging and screen brightness change thermals too.

The `kgsl` files exist on Adreno only. A Mali phone has other ones, and they differ by maker; on one Exynos phone they were
`/sys/kernel/gpu/gpu_clock`, `gpu_max_clock` and `gpu_busy`. Phones without a fan lower their limits within minutes: log
clock, limits and skin temperature (`adb shell dumpsys thermalservice`) during the whole run, not only before it.

Pick a scene that repeats exactly (the title screen, a loaded save standing still, a cutscene) rather than free
movement. Note the resolution, graphics settings, renderer and fps limit in effect (launcher options), since all
of them change the result.

## 1. Frame timing

```powershell
python ext/android-port-build/tools/measure_frames.py --serial <serial> --pid <pid> --seconds 20 --out build/frames/<label>
```

It captures SurfaceFlinger timestats for the game's layer and the game's own DXVK counters, and writes
`receipt.json` (summary), `present-timestamps.txt`, `dxvk-metrics.txt` and `target-layer.txt` into a new folder (it
never overwrites). The launcher's FPS counter option shows the same live on screen.

GPU-bound or CPU-bound: if the GPU is near 100% busy at its maximum clock, CPU work will not help; if GPU busy is low
and a game or render thread is saturated, it is CPU-bound.

## 2. CPU: where the threads spend time

The app is built debuggable, so simpleperf can attach without root. On some devices profiling is blocked until:

```powershell
adb shell setprop security.perf_harden 0
```

```powershell
python ext/android-port-build/tools/profile_cpu.py --pid <pid> --serial <serial> --duration 15
```

It checks that the installed APK is the one in `build/apk/<apk>.json` (the receipt) and that the local unstripped
library matches it, snapshots the symbols, records `cpu-cycles:u`, builds the binary cache and writes
`report-self.txt` and `report-callgraph.txt` under `build/cpu-profile/<pid>-<time>/`. A mismatch means: rebuild and
reinstall, or pass the receipt of the archived build that is installed (`--receipt`). `--extra-symbols` adds
unstripped copies of other packaged libraries (DXVK, OpenAL from `ext/android-port-native-libs/build/`).

Reading it:

- Sort by thread first. A game usually has one game thread and one render thread doing most of the work; the busiest
  of the two is the limit.
- `sub_XXXXXXXX` symbols are lifted functions (see `triage-crash` to find their source). A flat profile across
  thousands of lifted functions means generated-code quality is the lever (lifter passes: call protocol, x87 locals),
  not a single hot spot.
- For a 64-bit game, check the build was `-O2` (the default of `build_android64.py`; `--opt-module <MODULE64 id>=N`
  sets one module). Look also for packed SSE that is still lifted lane by lane (long runs of scalar loads and stores
  in one function); the lifter's `sse_<form>()` helpers vectorise. `dispatch` high in a 64-bit profile means many
  indirect calls or imports; check the generated C calls fixed targets directly (`L_<address>(c)`, not
  `dispatch(c, 0x...)`).
- Host shims and `libdxvk_d3d9.so` share on the render thread show the cost of the Direct3D path.
- `python ext/android-port-build/tools/gl_share.py <profile dir> --objects build/<task>/obj` gives the OpenGL ES
  share of the game thread when the GLES renderer is in use.

For a quick, tool-free comparison of two builds: the busiest threads' CPU time from `/proc/<pid>/task/*/stat`
over a fixed 20 s on the same scene, two or three runs each.

## 3. Host lock contention

Every 10 s the host log has `[gates]` lines (a 64-bit game needs `HOST64_GATES=1` in `userdata/env.txt`): the
busiest gated shims (calls), and the shims that held the host lock longest and whose callers waited longest (ms).
Large wait times mean threads serialise on the host: the fix is a shim that does not need the lock (see
`implement-win32-api`, section 3), not a faster lock. A `[stall]` block means no
guest thread made progress for 5 s and lists what each was blocked in.

## 4. GPU: time per render pass (Turnip)

Set the trace variables before the driver loads, with `userdata/env.txt` (one `KEY=VALUE` per line):

```
MESA_GPU_TRACES=print
MESA_GPU_TRACEFILE=/sdcard/Android/data/<package>/files/userdata/gputrace.txt
```

Start the game, hold the scene for a short while (the file grows by about 100 MB per minute), stop it, pull the file
and summarise:

```powershell
adb pull /sdcard/Android/data/<package>/files/userdata/gputrace.txt build/gpu/
python ext/android-port-build/tools/gpu_passes.py build/gpu/gputrace.txt 10     # skip the first 10 s
```

It groups GPU time by pass kind (size, attachments, depth, bytes per pixel) per frame. Remove `env.txt` and the trace
afterwards, and tell the user you did.

## 5. Turnip flags and driver choice

`userdata/turnip-flags.txt` (first line, becomes `TU_DEBUG`) and `userdata/turnip-driver.txt` (path of another Turnip
build in the app's files) let you compare without rebuilding:

- `sysmem` vs `gmem` vs Turnip's own choice (`autogmem`): the port's default may force sysmem
  (`PORT_TURNIP_SYSMEM` in `port_game.h`) because a GMEM (tiled) submission hangs on some driver versions. GMEM is not
  automatically faster for a deferred renderer with big FP16 targets; measure.
- `flushall`: a workaround for a skinning corruption on some Adreno GPUs that costs several percent of GPU time; turn
  it on only to test for that bug.
- `nolrz`, `noubwc`: bisect rendering faults.
- DXVK options go in `userdata/dxvk.conf` (for example `d3d9.floatEmulation`).

## 6. PanVK on Mali GPUs

Ask which renderer is selected before measuring; players switch between PanVK and OpenGL ES to compare. DXVK's
`PanVK: in use:` line lists its changes for this driver. In a 64-bit port it is in the host log, in a 32-bit one in DXVK's
own log, `userdata/app_process64_d3d9.log`. Each change is a switch in
`ext/android-port-native-libs/dxvk/panvk_tuning.h`, and `userdata/env.txt` turns single ones off without a rebuild:

```
VOID_PANVK_TUNING=-uploads,-gpu
```

- Name single switches. `VOID_PANVK_TUNING=0` turns all off, the memory savings included, and Android may then kill the
  game for low memory.
- `VOID_TARGETED_WAKES=0` (32-bit host), `HOST64_EVENT_LAG=0` and `HOST64_PRESENT_UNLOCKED=0` (64-bit host) do the same
  for the host's part.
- `gpu_passes.py` and `TU_DEBUG` are for Turnip and say nothing here.
- A change that gains nothing in a simple scene may gain in a full one; test it in the heaviest scene before dropping it.
- The first run after a pause is faster whatever was switched. Do not count it, or switch back and forth within one run.
- The GPU clock follows the load: with less work the phone lowers the clock and fps stays the same. Compare busy share
  times clock.

For a new switch, follow the existing ones: false on every other driver, a unit test in `tests/test_dxvk_panvk.py`, and
for anything that moves clears, copies or draws the pixel comparison `tests/test_dxvk_partial_clear_gpu.py` on a device.
Set `PORT_TEST_ANDROID` to its serial, or the test is skipped, and `PORT_TEST_VULKAN` to a PanVK library on the device, or it
runs on the system driver and passes without touching a switch.
The included driver itself cannot be patched or rebuilt.

## 7. Report

For each build: device state (GPU clock, temperatures), scene, settings, fps or frame times (median and worst),
CPU ms per frame of the two busiest threads, GPU busy %. Attribute a change only when the difference is larger than
the spread between runs of the same build.
