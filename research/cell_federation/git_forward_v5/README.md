# V5 ordinary Git publication and separate reconciliation

The ordinary fast-forward Git push succeeded from 9a236cf2c4c282f31fdb13b6daf3011a4ca2307d
to 4f1bcfc65bfbc5e95c70d19cd353fc3bc4189ed5. The local source ref is
research/cell-live-learning-delivery-v2-20261228-f83; the GitHub destination is
research/cell-federation-20261227-f83 (draft PR 8823). No new remote source-named
branch was created, and no forced push or hook bypass was used.

## Original outcomes

The original V5 wrapper has 22 command receipts. The normal push exited 0 after
32.114563500 seconds, and the subsequent independent Git ls-remote exited 0
and returned the target commit. The later Mac GitHub API read exited 1 with a
TCP connection timeout. The wrapper therefore remains complete=false; its
original source_after is null. This package preserves that original failure.

The actual owned SSH leader was reaped with exit 0 and the loopback listener
was observed closed. The cleanup record proves this leader/listener scope,
not the completion or CPU cost of arbitrary descendants or remote daemons.

## Separate subsequent observations

Root obtained an independent connected GitHub API observation of the same
destination at 4f1bcfc65bfbc5e95c70d19cd353fc3bc4189ed5. Its exact saved
response text and metadata are included without changing the failed Mac API
receipt. The observation is sequential, not an atomic cross-system snapshot.

A separate read-only local reconciliation then completed seven Git reads.
It verified the frozen source ref, HEAD, target tree, ancestry and clean tracked
source/index. All seven publication source pins and 99 selected original/source
files were checked before and after. All 22 original command receipts were
bound to their original stdout/stderr. This reconciliation launched no new
push, tunnel, API call, model, test or build; the original wrapper remains false.

## Preserved implementation and evidence

FORWARD_V5_METADATA_V1.tar.gz contains the complete V5 preparation, frozen
source, actual execution and reconciliation directories, plus the exact
preparation/freezing/reconciliation scripts, root connector observation and
runtime tool envelopes. FILES.jsonl maps every member to the original path,
size and full SHA-256. The sealer reads every member back and compares every
original again. No binary/model/test output is replaced with a projection.

The publication source used the existing strict Pocket SSH alias and a
single-command loopback SOCKS proxy, with TLS verification unchanged and
credentials consumed only by the existing Mac helper. Normal hooks were
awaited naturally. The actual host request had a null timeout; the supervisor
implementation and normalized request were checked before Git/SSH effects.
Trace switches were removed, not set to the truthy string 0.

This is delivery/provenance evidence. All measured command costs retain their
actual direct-process scope. Full lifecycle cost and production/reward
authority are false. No statistical, native-performance or useful-work
qualification is inferred from a successful Git push.
