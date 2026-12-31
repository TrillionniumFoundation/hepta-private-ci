# Verified on-device NPU shadow collection, revision 2

The deployed App completed one Notes workflow with GPU as the business backend and NPU as an explicitly selected, noncommitting shadow. The final collection contains 58 original files: one readiness probe and 12 actual business-input comparisons, including their original native outputs and cleanup chain.

This is a successful business-input shadow result. It is not an NPU business-backend qualification, a foundation-model training result, or proof of general app control.

## What was actually checked

The frozen historical validator accepted all 12 business comparisons under the same original task, worker and nonce. Each comparison uses the original feature vector, parent state and GPU result, with a complete same-call native NPU result. At least one business input is non-bias, and the readiness probe is explicitly separate.

The independent historical audit reproduced the original validator result exactly. It also checked all 58 raw files, the recorded before/after process identities and directory inventories, and all 66 recorded read-only collection command arguments against the frozen collector.

The one-use selector's 120-second claim interval is checked separately from each forward's original operation deadline. No deadline was extended. All returned business results were within their respective operation deadlines; the smallest observed margin was 637 ms.

The GPU remained the sole source of business candidate and committed state values. NPU shadow outputs did not grant input authority or advance workflow state. The original typed-action and independent effect-readback path remained responsible for the completed Notes workflow.

## Numerical and timing observations

| Measurement | Observed result |
| --- | --- |
| Business-input shadow forwards | 12 |
| Separate readiness probe | 1 |
| Maximum NPU/GPU state absolute error | 0.00046819448471069336 |
| Existing state comparison limit | 0.005 |
| Maximum NPU/GPU head absolute error | 0.009125709533691406 |
| Existing head comparison limit | 0.02 |
| Native graph execute minimum / median / maximum | 2.530157 / 2.780599 / 5.761979 ms |
| Native business-step interval minimum / median / maximum | 3 / 4 / 10 ms |
| Individual positive HTP event minimum / median / maximum | 1908 / 1965.5 / 3088 microseconds |
| Native open / close intervals | 473 / 242 ms |

The execute timings are one-task observations, not a stable benchmark or whole-agent latency. Nested profile events were not summed. The native-open interval does not include every Java-side artifact verification and startup cost.

A separately executed CPU reference replay of the same 13 captured input/parent pairs passed with the original weights and provider. Its maximum GPU/CPU errors were 5.960464477539063e-8 for state and 9.5367431640625e-7 for heads. Maximum NPU/CPU errors were 0.00046813488006591797 for state and 0.009125471115112305 for heads. This publication references that existing replay; it does not add another execution count.

Native execution used the ordinary installed App process, pinned private QNN 2.37 artifacts, backend 6, 174 graph nodes and 212 tensors. Actual signal capabilities were abort supported, finalize unsupported and execute supported, with status values [0,1000,0]. Explicit retire-and-drain cleanup completed. Hard cancellation and a guarantee of native return by the requested deadline are not established.

## Preserved first collection failure

The first read-only collector stopped before reading the first task file. Android mksh did not pass its private descriptor 3 to an external stat process, and stat reported that /proc/self/fd/3 did not exist.

The successor changed exactly the two descriptor metadata reads to:

```sh
stat -Lc ... /proc/self/fd/0 <&3
```

This deliberately inherits the already-open descriptor as stdin. It does not substitute a pathname-only check or a cross-process proc lookup. Original UID, inode, mode, size, hash, bounded-read and final-path checks remain in place.

The original failed output is retained. The completed Notes task was not replayed to recover collection. Revision 2 read the same completed task's originals into a new output directory.

The qualified private revision passed 178 local and 178 HOST checks. The added regression executes a real host shell/stat fixture that closes descriptor 3: the original version fails, the new version succeeds, a replaced final pathname is rejected, and wrong mode is rejected. These are host shell fixtures, not claims of Android emulation. The actual Android collection was subsequently executed once by the device owner and passed.

## Contents and limits of this publication

The six .py.template files are sanitized source-review templates. Private host paths and device bindings have been removed. They are not a ready-to-run or independently qualified public collector. A real deployment must supply its own reviewed bindings and rerun qualification.

This package contains no APK, native library, SDK, weights, raw phone receipts, runtime configuration, signing material, private task identifiers or phone-control command invocation.

The checkpoint remains a locally authored, weight-edited 4,092-parameter model with 32 features, 64 state values and 28 heads. No new training occurred in the collection or replay work.

A future NPU business backend still needs a full trajectory whose later parents come from NPU-produced state committed after verified typed effects; an internal explicit runtime selection; corresponding business evidence consumers; cancellation and late-result rejection; and real Notes, JD and Flight qualification. Merely changing a selected_for_business flag would not establish any of those properties.
