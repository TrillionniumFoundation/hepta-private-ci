# ScaleNet external controller — draft integration

This controller is source only. It has made no provider calls, staged no private
checkpoint, allocated no runtime, and run no model. The current scientific
protocol remains `DRAFT`; the entry rejects it before importing the scientific
helpers or invoking the account launcher. Actual Runtime244 whole-input and GPU
profile smokes, the final source closure, and the controller plan must be frozen
before an actual study can run.

## Authority and custody

One authorized private host controller owns the original plan, source directory,
account state, operation journal and fetched files. The plan's whole byte count
and SHA are passed to the controller by that owner. The script hashes the full
installed source manifest before each official CLI call, preserves the exact
command and raw stdout/stderr, and independently reads every fetched file.
Canonical JSON commitments provide consistency and custody under this trust
root. They are not provider signatures and do not authenticate an arbitrary
caller-supplied JSON document or defend against a hostile process with the same
UID. No credentials are copied into the plan or artifacts.

The controller consumes an already task-owned, bound GPU allocation. It does
not create one. It checks original create/bind bytes and obtains a new official
`manage reconcile` observation for the same provision key, account, endpoint,
kernel and session. The two Phase A jobs must both have a successful formal
terminal, stopped process group, successful exact worker receipt, complete
waited cost and all nine original files before either Phase B is assembled.
The allocation may remain owned across these four sequential jobs. Its final
release is a separate official action and has separate observed cost.

## Exact interface mapping

The primary API source is Runtime PR244, commit
`a12c1cfda93278ddc17638e55e3d022f3d59f655`. `SOURCE_MAP.json` records the exact
files and source locations. The already running Renewal fresh study stays on
its original provider release; this draft neither upgrades it nor adopts its
allocation.

| Operation | Original interface and requirement |
|---|---|
| Reconcile / release | `wrapper alias manage reconcile/release --key P`; unscoped |
| Submission lookup | `wrapper alias --provision-key P run inspect-key --key S`; original key must be absent |
| Submit | Scoped `run submit --key S --code-file CODE --input-manifest MANIFEST --wall-seconds 3600`; one call |
| Dispatch / terminal | Scoped `run run/status --job-id J`; one dispatch, fresh terminal status |
| Whole fetch | Scoped `run fetch --job-id J --artifact NAME --destination EXACT`; original complete JSON plus independent local file hash |
| Profile | `runtime.profile_sha256` is the bound `Profile.fingerprint`; `lease_identity.resource_contract_sha256` separately identifies the research resource contract |
| Installed source | `external_runtime_qualification.runtime_source_manifest_sha256` is SHA256 of the controller canonical encoding of the complete private `account.installed_sources` list; the same manifest must be retained in actual qualification |
| Worker source | `runtime.supervisor_source_sha256` equals `external_runtime_qualification.owned_supervisor_source_sha256` and the actual bundled source file |

The installed list contains `{path,pin:{bytes,sha256}}` for the actual wrapper and
its complete curated source closure, including the four fixed Runtime244 core
files. These private source paths remain outside public evidence. Wrapper
arguments are a list, never shell interpolation; profile/state/email overrides
are not accepted by the scoped account launcher.

## Four immutable jobs and whole inputs

The fixed order is `A/full`, `A/noprice`, `B/full`, `B/noprice`, each with its own
original key. Existing keys are refused. A saved intent with no acknowledged
completion is unresolved; this script neither repeats that operation nor
chooses another key. The sole owner must reconcile that original identity.

Phase A receives three whole files: the full scientific source ZIP, original
model source, and original parent checkpoint. Phase B receives those three plus
both original Phase A `OBSERVATIONS.zip` files and its own original Phase A
`WEIGHTS.zip`, for six whole inputs. Both small original `PACKS.json` files and
the complete canonical two-parent admission are inline in the original B
code/config. No extra input is needed for the admission. All inputs obey the
original eight-file, 32 MiB individual, 128 MiB aggregate contract; code remains
at most 262144 UTF8 bytes. The official adapter snapshots, hashes, uploads and
reads back the complete inputs under the original dispatch claim.

The stdlib bootstrap verifies the entire source ZIP and every source member,
creates each file and directory durably, then execs the pinned supervisor in
the same PID and official process group. Both supervisor and worker use `-B`;
no nested session or process group is created. Source setup CPU is retained in
original stdout and is included in the supervisor's cumulative self prefix.
The worker's full `wait4` measurement remains separate. The 3000-second soft,
3300-second supervisor and 3600-second official job limits are unchanged.

## Nine complete fetched objects per job

Six artifacts are declared: `science/WEIGHTS.zip`, `science/CAUSAL.zip`,
`science/OBSERVATIONS.zip`, `science/PACKS.json`, `owner/OWNED_LAUNCH.json`, and
`owner/OWNED_FINAL.json`. The adapter automatically adds `INPUT_RECEIPT.json`;
the runner adds `stdout` and `stderr`. Those last three names are not manually
declared. The script fetches all nine complete files and stores all nine raw
fetch responses. The original code/input/profile/job identity is checked
throughout.

The official status exposes the complete manifest entries and the cloud's
manifest size/SHA, but no separate CLI command exports raw `artifacts.json`.
For successful jobs only, this controller reconstructs the exact canonical
manifest from the five original identity fields, entries and empty errors list.
It uses the frozen runner's UTF8/sorted/compact/no-newline encoding and requires
exact equality with the original cloud byte count and SHA. Evidence labels this
as reconstruction, not an additional provider observation.

All three scientific ZIPs are opened using the already qualified `owned_io.Pack`
whole-file/CRC/member checks. `PACKS.json` must bind those exact three files and
the original `RESULT.json`. The controller rebuilds both frozen DEV selections,
their shared barrier and selected-candidate commitments. It then calls the
actual `parent_admission.admit` and `match_contents` helpers before committing
the resulting admission SHA in either B job. Phase B independently repeats its
existing full parent content checks before any HELD preparation.

## Failure and cost rules

A nonzero, incomplete, missing, stale or unknown A result prohibits B. Original
failed bytes are retained. If the formal process group is proven stopped and
every published artifact has been fetched, a known failed phase may release
the same owned allocation. Unknown dispatch, uncertain cleanup, failed fetch,
or unacknowledged release remains unresolved; it never authorizes continuation
or another allocation. The official release also performs its own original
ledger/ownership/idle checks.

Each CLI call records actual local return code, wall time and waited-child CPU.
The local wrapper's exit is never interpreted as proof of remote cleanup or
zero remote work. Remote scientific wait4 cost, supervisor prefix, input receipt
setup cost, local fetch/controller cost and release cost remain separate;
inclusive quantities are not summed twice. Final receipt/exit tails not measured
by an earlier prefix are not labelled complete. Source/admission/setup errors
before the helpers load still emit a stdlib local cost/failure prefix to stderr.

The controller produces no claim of fresh statistical confirmation, improvement
or production adoption. Its complete result means only that the fixed four
scientific jobs, their required evidence and the final release all passed this
contract. The scientific paired report remains the separately qualified reader.

## Remaining real prerequisites

1. Install and qualify the exact Runtime244 source closure without changing the
   ongoing Renewal provider route or its unresolved jobs.
2. Complete the original whole-input transport and fixed GPU environment smokes.
3. Freeze the actual scientific profile, exact parent/source pins, complete
   installed source manifest, canonical plan and task-owned allocation identity.
4. Independently review this controller revision and its source-only controls.

Manufactured source/serialization controls establish none of these provider
facts. All original failed and unknown provider observations remain evidence.
