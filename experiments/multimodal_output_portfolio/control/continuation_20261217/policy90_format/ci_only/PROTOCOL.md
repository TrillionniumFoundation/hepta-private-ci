# Independent policy90 format-only CI gate

## Purpose and activation

This is a new engineering check of the actual push-event tree. It does not
retry, replace, or infer the outcome of desktop job 1a287d2e763-774e-479c,
whose historical state remains unknown. It runs no research calculation,
model, training, decoder, policy90 verifier, TT consumer, or NPZ recomputation.

The workflow activates only when RUN_FORMAT_CI.json changes on the research
branch. Publish the reviewed helper, workflow, contract, and preceding research
changes together in one final activation. The helper accepts only push attempt
1. There is no schedule, authored retry, history deepening, or scientific replay.
Pinned third-party actions can have internal behavior beyond this helper.

## Actual source and format semantics

Checkout uses github.sha, depth 128, no tags, no submodules, no LFS, no retained
credentials, and the explicit sparse paths. The helper verifies HEAD against
the event, the real c48dc9df0021443679094df8d0fbedfa1fdf134e ancestor, and every
selected original against its byte count, SHA-256, and Git blob identity in
the actual event tree. It refuses a missing base without fetching or deepening.
The prepared-against commit is context, not the eventual event identity.

Eight reviewed legacy code files and five formatter sources have fixed pins.
The two concurrent shared_prefix sources are outside that pin list. The NUL
diff still covers the complete base-to-event tree, including concurrent changes,
without a source-directory filter. Every formatter-owned path detected by the
conservative guard blocks this sparse check, including a path omitted from disk.
The helper does not modify the guard or substitute a fabricated Git diff.

Only the full, pinned frozen_phase.py supervisor is imported from this project.
Other research Python is copied and hashed without execution. Genuine just
1.51.0 runs from codex-rs as just fmt --base c48dc9df0021443679094df8d0fbedfa1fdf134e.
CPython and recipe python3 must both be 3.12.16. Original recipe output such as
"No changed files need formatting." is retained. A pass does not claim that
the formatter owns or reformatted experiments Python or YAML. Acceptance also
requires clean Git diff/status and unchanged selected original bytes afterward.

Git commands receive core.preloadIndex=false and index.threads=1 through the
documented command-scope GIT_CONFIG_COUNT/KEY_n/VALUE_n environment. The fixed
environment reaches every supervised command and is inherited by real just,
the unchanged shell adapter, format.py, and its Git subprocesses. The recipe
does not reset it or override these keys. Existing inherited-config rejection
still runs first; no repository, user, or system Git config file is modified.
These two settings disable parallel index preload and multithreaded index
loading; they do not skip status, diff, source pins, or ownership checks.
Official semantics: https://git-scm.com/docs/git-config (core.preloadIndex,
index.threads, and ENVIRONMENT). All original resource limits remain unchanged.

## Bounds and original evidence

The helper confines itself and inherited children to one available CPU, nice 15,
per-process RLIMIT_AS 256 MiB, per-process CPU soft/hard 20/21 seconds, and a
4 MiB per-file limit. These are not a cgroup RSS limit or an aggregate CPU cap.
It records self and reaped-child user/system CPU separately, adds CPU only, and
reports their separate Linux peak RSS values without adding RSS peaks.

The helper clock begins at its first monotonic sample. Commands share the
116-second phase deadline, at most 60 seconds each, with the unchanged frozen
supervisor's 2-second group cleanup. Final acceptance must be within 120 seconds.
An 8 MiB artifact envelope is observed and checked; it is not a storage quota.
Checkout, tool setup, and upload are outside that helper clock and within the
5-minute job limit. The helper step also has the platform's 2-minute timeout.

Each attempted command retains raw stdout/stderr and the frozen supervisor's
receipt. Exit success and group_absent=true are required before continuing.
Selected raw sources, execution receipt, and byte/hash inventory are uploaded
on normal failure as well as success. Partial logs remain useful after a forced
termination; complete publication is not promised if the runner is killed.
The inventory excludes itself and the later workflow platform metadata, whose
raw JSON and SHA-256 sidecar are also retained. No token-bearing event object is
serialized. The workflow records only explicit run identity and step outcomes.

## Preparation status

The initial package had a successful syntax/pin preparation check. Its actual
run 50250701225 attempt 1 failed at the pre-format Git status command, before
just fmt was invoked. The complete original failure artifact remains unchanged.
This minimal revision adds only inherited Git index-thread controls and receipt
metadata. Its new source identity is recorded in the contract. No tests, helper,
formatter, or scientific module were executed while preparing this revision.
Actual acceptance remains pending ROOT's new source-event run and original logs.
