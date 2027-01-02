# Ctrip 024: permission-page transition interrupted a coherent read

## Confirmed outcome

The fresh Ctrip 024 task failed before its first model round. The broker created the owned background display, but permission preparation returned `PROFILE_PERMISSION_LEAF_CHANGED_DURING_READ`. The application then reported that its background response ended early. This is a failed task, not a successful flight search.

The broker's original preparation request started at monotonic time 814526876 and had a fixed deadline of 814544871. The primary refusal was recorded at 814532839, leaving 12032 ms. The failure therefore does not demonstrate exhaustion of the original request budget. The older Ctrip 022 monitor-budget diagnosis must not be substituted for this new execution.

## What changed during the read

The permission activity exited while the reader was collecting multiple parts of a task snapshot. The before/after observations retained the same real root and leaf Binder identities, task IDs, display, user, parent relationship, full application UID, and target launch components. The top activity changed from the Android permission controller to the selected Ctrip home activity. Activity counts and launch-cookie lists changed with that transition.

The complete TaskInfo comparison correctly rejected the incoherent sample. Its first failure was in `ProfileOwnedTask.observeStateSample`, reported at line 2739, called by `initializationState`, reported at line 954. These line numbers come from the actual producer's recorded stack. The exact current production source has not yet been retrieved in this offline checkpoint.

The later `PROFILE_MONITOR_LIFETIME_CHANGED` report occurred after the primary refusal retired the public scope. It is secondary evidence, not the initiating cause. Retained actual-Binder checks and the later owned-leaf retirement checks succeeded. The original task's unknown-cleanup result was preserved; a separate original-controller current-absence proof subsequently permitted recovery and release of the helper display. That proof does not turn the original task into a successful task.

## Candidate correction requiring source review

A possible correction is to discard an entire incoherent initialization sample after a narrowly recognized permission-controller-to-selected-target transition, and obtain a new complete sample under the same original request deadline. No mismatched tuple may be accepted. Binder, task, display, user, parent, selected target, full scope, clock, retirement, freshness, and cleanup gates must remain intact. An unsafe identity change must remain a refusal. No input may be replayed and no old request or lease may be extended.

This checkpoint contains **no such production patch**. The remote source lookup timed out and the tunnel subsequently disconnected. Implementation must wait for the complete actual source and current 025 class provenance. Meaningful qualification must exercise the actual changed production method, both allowed whole-sample discard and unsafe identity changes, expiration, retirement, and the final coherent-read requirement. Any correction belongs to a later version; frozen 025 remains unchanged.

## Evidence custody

The four original records were collected by the parent workflow under its original operation lock. Their full private contents remain on the authorized host. This document records only previously inspected failure facts and exact file hashes. It does not claim that those remote bytes were freshly re-read during the outage. `CTRIP024-EVIDENCE-PINS.json` retains the exact custody references and the distinction between the original failure and subsequent independent recovery.

The collector itself is locally available as `release024/read_ctrip024_originals_after025.py`, SHA256 `43a60bec97dbf9dbb1db2c621fee84b370dd340a89eec7f4ce7c974512070d97`. It reads four fixed, hash-bound historical files and does not write to the phone. It is provided as provenance, not an instruction to rerun it against an already-created output directory.
