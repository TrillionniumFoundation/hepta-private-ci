# Matched S48 GD128 — private inline Kaggle CPU envelope (DRAFT)

This package prepares one new request; it has not executed the original
arithmetic or contacted a provider. Every generated admission status is
`DRAFT_NOT_AUTHORIZED`. The account entry, inline source bundle, owner and
scientific entry must all receive separately reviewed frozen metadata before
any execution. No existing UNKNOWN request is resumed, replaced or repeated.

## Unchanged scientific question

The method is **rounded exact-gradient GD128** on the same 48-row linear system,
old anchor p, fixed right side c and matrix used by the anchored analytical
repair. It is an information-matched training baseline, not a claim that the
two finite algorithms optimize the same objective. It is not a timing
comparison against ordinary F64 training. The
old all-world Bellman least-squares GD128 has a different objective and remains
a separate baseline.

| Method | Objective / numerical operation | Final acceptance |
|---|---|---|
| Existing anchored analytical repair | Minimize ||delta-p||^2 subject to A_S delta=c, using exact RREF and one final-Q rounding; then test all inequalities | Same657 represented rows and B0 coordinate domain; R0 reported separately |
| This rounded exact-gradient GD128 | Reduce phi(delta)=||A_S delta-c||^2/2 from p for exactly128 rounded steps | The same657 represented rows and B0/R0 predicates; a low residual is not acceptance |
| Existing ordinary F64 global GD128 | Concatenated32-world Bellman least squares,128 steps with an R0 projection | Its original R0 task; different target/system from S48 |

The first two share A, S48, parent q0, anchor p, c and the final checks. The
analytical method is an equality projection followed by inequality acceptance,
not an unrestricted minimum-norm solver for all657 inequalities. For compatible
equalities, exact unrounded gradient descent in its convergent real-arithmetic
limit approaches the nearest-p equality solution. That limit does not identify
the128-step rounded endpoint with the analytical optimizer, or establish an
algorithmic win at a common constrained optimum. No residual/feasibility result
has yet been computed for the five original inputs by this GD method.

The algorithm remains exactly the nine reviewed source/config files from
`9d61e349bf89a8bf21701de1a0ee8df8cc84393b`. The 48 rows, tau=2^-52,
source-defined step size no larger than 1/||A_S||_F^2, 128 simultaneous rounded
updates, final q0+delta rounding, endpoint128 choice, 5M primitive cap,
16,384-bit retained arithmetic cap and 8,192-bit RN cap are unchanged.
Complete work is checked at 4,145,705 attempted/completed primitives,
18,816 updated coordinates and 147 final words, with all 657 raw and
represented inner/outer rows retained. The original R0 predicate remains
separate from the B0 coordinate and B0 L2 predicates. Completion is not
constraint acceptance, checkpoint attainment or fresh quality.

## Original input closure

The five whole objects are matrix.npz, vectors.npz, rhs.npz, system.json and
original_result.json: 205,880 raw bytes in total. Their complete identities
are those in the unchanged ORIGINAL_CHECKER_PROTOCOL. The version1 original
projection package has 2,937,329 bytes and SHA256
`915cf74dd9a5cad7a1c05af29b7f2e362e2c39a107f6e46aa6ddab0a0b87ffbb`.
Its 34 data members were CRC/SHA checked, and these five objects were recovered
without decoding NPY arrays. Safe recovery is commit
`de611b6bc263bb5ca3e43b29f20679d644e8ec6f`.

The full parent gzip is old provenance only: 172,562 bytes,
SHA256 `b412cd6743563caaa57d66399c46afdd7394bfd4fe4c964a84e221b3c23ffd24`.
The GD reader obtains q0 from the authenticated original matrix payload; it
does not read, build or apply a full checkpoint. Parent B49/nonhead protection
and a model attainment experiment are outside this request. The old
ADAPTER_DRAFT.md is retained byte-for-byte as historical source; its then-open
input-location paragraph is superseded by the recovery evidence above.

The private input archive contains exactly five opaque byte objects. The
source/config archive is distinct and contains no private arrays. The script
inlines both archives privately. No new Dataset, mount selection, download,
wheel installation, account or model source is needed. **payload.py and the
input archive must not be committed to public Git.**

## Execution chain and source binding

1. The task-local account entry checks its whole protocol and four sources,
   the exact original account launcher SHA, configured account, literal original
   venv invocation and complete private payload. The three adapter modules and
   isolated OAuth loader are unchanged. It requests targetless/private CPU,
   no internet, no attached data/model sources, session timeout300. Whether
   that provider timeout is a hard service limit remains unobserved.
2. A small generated bootstrap checks the complete source ZIP and loader
   bytes before executing the loader. The loader checks all 18 source/config
   objects and admission statuses before even base64-decoding the private ZIP.
   It claims fresh fixed scratch/export roots and authenticates/copies all
   five input objects without semantic array decoding.
3. The new external wait adapter launches the exact original 9bc owner once.
   It durably writes a claim before Popen, retains a launch ACK, uses pidfd and
   wait4 for that direct child, and preserves an UNKNOWN when cleanup is not
   proved. The original owner remains a subreaper with exactly one cooperative
   no-spawn scientific child and its original P_ALL/ECHILD checks.
4. The owner uses its independent protocol and a new thin `run.py` bridge.
   The bridge authenticates the independent scientific protocol plus all nine
   old scientific files, records the actual Python observation, admits the
   predeclared CPython3.13/Linux/x86_64/little-endian domain, then calls the
   unchanged scientific `run.main()` once. It does not alter numerical globals,
   spawn a process, retry a block or select another candidate.
5. Only an externally reaped owner with its own complete science cleanup
   proof permits reading its fixed results/archive/logs or the bridge receipts.
   Timeout/unknown paths export only the loader-owned small receipt and already
   closed original input/source byte copies. They do not traverse a possibly
   live scientific tree. Owner reap alone is never called science cleanup.

The original owner requires `FROZEN_FOR_ONE_LOCAL_STUDY` and four owner limits;
the scientific entry requires `FROZEN_FOR_ONE_ORIGINAL_ROUNDED_EXACT_GRADIENT_GD128`
and its seven body limits. These are different contracts. The bridge prevents
silently substituting one schema for the other. Hashes are acyclic: the owner
protocol binds the science protocol; the outer bundle binds the exact owner
request. The scientific protocol identifies that outer binding without a
hash cycle.

## Budget and evidence limits

| Layer | Fixed limit or interpretation |
|---|---|
| Scientific body | 110 CPU seconds / 135 wall seconds; 512 MiB AS |
| Original child hard limits | CPU120/125; source then lowers AS to512 MiB and file size to16 MiB |
| Original owner | child wall140, cleanup3; whole120 CPU /150 wall |
| Full payload qualification | payload self delta + external wait4-inclusive owner tree <=120 CPU; initial bootstrap through completed exports <=150 wall |
| Timeout cleanup | at most3 extra seconds to acknowledge the killed owner; always failure/unknown, not extra scientific budget |
| Inherited ceiling | CPU480/485 and AS2 GiB only to establish the unchanged owner/child limits; not an allowed scientific expenditure |
| Original scientific storage | 24 MiB total,16 MiB each,96 files,64 MiB free-space gate |
| Provider export | 40 MiB total including reserved64 KiB manifest; at most20 named files |
| Remote request | private CPU/no internet, timeout300; external provider terminal still required |

The observer runs in the loader process. Its self CPU is not added twice.
External wait4 includes the owner and descendants already waited by that owner;
internal body/owner costs are retained as breakdowns and not summed again.
The final summary/manifest writes, interpreter exit and provider finalization
are an explicitly unmeasured tail until independently observed; none is
reported as zero. If a writer remains unknown, complete scientific CPU is null.
The new whole envelope includes the bridge and byte transport overhead, so it
does not enlarge the old 120/150 scientific allowance.

This is a new source adapter, not a new general subprocess sandbox. Its fresh
owner assumption is the reviewed fixed no-spawn body. Existing public controls
proved the mathematical toy mechanisms, not every new Kaggle entry failure.
No additional tests or provider probes have been performed for this DRAFT.
The two original public controls at `625748f318c674272e5667c906815bbc55da121e`
remain the only numerical controls and will not be rerun for packaging.

## Preparation and collection

SOURCE_ORIGINS.json maps exact upstream files to the local build layout. Copy
those bytes unchanged, place the five recovered inputs in an independent
private directory, then invoke only the stdlib assembler with that directory
and a create-only output. Its required --configured-account has no public
default: pass the already authorized configured alias privately. Public entry
metadata is explicitly a projection, not the complete private protocol bytes;
only the private protocol's full hash and byte length are published. Earlier
published DRAFT history is preserved rather than rewritten. The assembler
checks whole source/input identities, parses source
AST, builds/readbacks the two ZIPs and measures the complete private script.
It imports no scientific module. Its output remains nonexecutable DRAFT.

The provider script limit is2 MiB for the entire private code. The actual
DRAFT assembly pins and measured size are in ASSEMBLY.safe.json. The original
input archive and full private payload stay private. The public record contains
their byte counts and hashes only.

Final acceptance additionally requires the original formal account receipt,
exact private owner/ref/version/source, provider terminal, source readback,
complete artifact list/HTTP whole SHA and original streamed ACK agreement.
An internal `qualified` field is only the local execution condition; it does
not substitute for provider evidence or change any old UNKNOWN identity.
