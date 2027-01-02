# 033 candidate: selected-history discovery retains the current observation

This is a HOST-qualified, one-class candidate derived from the actual signed/installed 032 class JAR. It is not an installed 033 product and does not claim complete phone, cleanup, model or business success.

## Observed failure and corrected attribution

The real Calculator 032 task reached display 1059, root 1345 and leaf 3875. Its first policy failure was `PHYSICAL_HISTORY_CANDIDATE_IDENTITY` during `TASK_LOCATION_CENSUS`. Actual 032 LineNumberTable maps `omittedVisibleRow:1355` to `omittedHistoryCandidate`; the earlier HOME attribution was incorrect.

The actual `lambda$requireUnlockedRead$43` branch at bytecode 163 checks `generalAppLease`. The explicit-readonly branch supplies null location at 197 and calls `ProfileTaskPlatform.targetSnapshot(PublicTaskRead,...)` at 229. That overload preserves the original read's start/deadline and uses monitor=null. Its physical-scope path called `SelectedUnassignedRecents.detect`, which used unscoped `inspectHistoryCandidates` before the caller's typed live context was available. The active 3875 row cannot satisfy the strict dormant row requirement root==task and empty Activities.

The unchanged 032 JAR reproduces this failure through the actual scope entry with all three original raw Recents inputs. Its existing typed scope parser and existing OwnedPair parser accept the same active row when supplied with explicit HOST task fixtures. The latter is only a parser test, not phone ownership evidence.

## Production change

Only `PublicDormantRecentRead.class` changes. Two original call sites pass the same raw String, target, live Snapshot, began, deadline, clock and monitor into one new private helper. The helper uses the existing scopeOnly + discoveryOnly reader, closes it within the same call, and returns only the original optional SelectedUnassignedRecents classification. It creates no OwnedPair, action/cleanup capability, projected Snapshot or exported census.

The two modified methods can be exactly reversed to their original instruction streams by undoing this single call redirect and its four argument loads. The other 39 original methods are preserved. Every other entry of the actual 032 JAR remains byte-identical. HOME/history parsers, finish, requireCensus, TaskFence, identity, physical protection, original read and lease limits are unchanged.

## Qualification and limits

The final HOST qualification has 29 checks, including 20 expected refusals. It covers the three exact Recents/Activities pairs, target UID, child user, display/root/name/leaf conflicts, missing input, original deadline and 1500 ms limit, clock and Activity reader failure, monitor binding/shortening/closure, physical target rejection and unchanged legacy General discovery.

Exact raw files and target wire are original evidence. Binder Snapshot/TaskInfo objects, token/cookie objects, clocks and monitor objects are declared HOST fixtures. The explicit retained-reader fixture checks the original raw/context handoff and deliberately throws `HOST_RETAINED_INPUT_UNAVAILABLE`; no retained proof is fabricated. Original finish reaches that reader and preserves the refusal. Full live finish/TaskFence/phone success remains a device qualification requirement.

## Reproduce

Use the pinned actual 032 JAR, Android API JAR and JDK listed in REPRODUCTION-INPUTS.json. The fixture files and all source files are included. Run:

```sh
python3 REPRODUCE.py --out /absolute/new/empty/output-directory
```

Optional `--parent-jar`, `--android-jar` and `--jdk` may relocate the exact pinned inputs. The output directory must not exist. The script performs only HOST Java compilation, exact method merge and the same finite regression; it never invokes adb, installs software, signs an APK, edits a Git ref or accesses the phone.

The reproduced donor contains exactly one production class. It must be merged into a new product identity and pass the normal ABI, D8, payload, signing and installer gates before deployment. The actual installed 032 and its retained task cannot be altered or declared cleaned up by this candidate.
