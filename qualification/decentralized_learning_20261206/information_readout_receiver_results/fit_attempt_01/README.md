# Receiver-only readout fit: sealed development results

This directory contains the complete original fit, its stored-array audit, and the lossless archive index. It is a development-data seal, not an independent-holdout result.

## Source and execution identity

- Frozen source: 35d9496f8ac5bf6a92db458d7eed7f0263a19159.
- Published replay qualification: 53941f8814ba8ffc7279a2d01b2ddfc8940f5f0d.
- Original fit job: 1a24bd1c2e1-e37d-14092, terminal exit 0.
- CANDIDATES.json SHA256: 8b403bf9d62bf8dc7186c587a47ee0727970c9fb0cd1b5ce52221b31ac787f1e.
- The closure lists 1044 original files; including CANDIDATES.json, the fit directory has 1045 files.
- No independent fresh data were generated before this fit seal and publication.

The source and protocol remain unchanged. The physical parents, policies, two input laws, four views, two bases and three ordered ridge values were specified before qualification. This study compares fixed representations and bounded decoder classes; it is not a new hidden-weight optimizer comparison.

## Counts and full cost

There are 72 physical cases: six seeds, two cached parent families, three original communication policies and two separately matched input laws. Each case fits four views times two bases with three ridge candidates.

| Item | Count |
|---|---:|
| Unique training episodes | 12288 |
| Unique validation episodes | 3072 |
| Physical training/validation forwards | 144 |
| Episodes processed by those forwards | 92160 |
| T-only replay calls / episodes | 144 / 92160 |
| Drive-only replay calls / episodes | 144 / 92160 |
| Original basis grids | 576 |
| Candidate lambda heads | 1728 |
| SVD decompositions | 1152 |
| Stored training/validation prediction vectors | 3456 |
| Selected heads, one per fixed view/basis grid | 576 |
| Development bitwise replay checks | 1008 |

The same source tasks are reused across two parent families and three communication policies. The forward episode count is therefore not an independent sample count. Each query branch has 512 training rows; sufficient rows do not imply a full-rank design. Original singular values, rank diagnostics and stationarity receipts are retained.

The original outer execution, including imports, took 297.4739451028872 s wall time, 286.742666 s user CPU and 1.812221 s system CPU, with reported maximum RSS 124736 KiB on the pinned Linux runtime. BLAS/OMP/MKL/NumExpr thread counts were all fixed to one. These are measured CPU-run costs, not GPU estimates or an end-to-end training speedup.

The existing parent-model construction/search cost remains inherited; this follow-up does not erase it. Qualification, replay checking, stored-array auditing, compression and publication are also distinct work, not free preprocessing.

## Stored-array audit

audit_fit.py is an independently written calculation path by the same research author. It does not import the simulator or original decoder, generate tasks, forward a network, refit a head, or perform a new SVD. It reconstructs only the declared views/designs and checks the original stored arrays and selection.

The audit completed with:

- 3456 bitwise prediction comparisons.
- 1152 bitwise normalizer comparisons.
- 3456 query-branch ridge stationarity checks.
- 576 first-minimum validation-selection checks.
- Maximum relative normal-equation residual 1.792877998261684e-12.
- Maximum relative intercept residual 2.3342832973073444e-14.
- Zero new network forwards, fits, SVDs or fresh-data accesses.

Its outer wall time was 16.6693879540544 s, including imports. Numerical ranks are those from the original sealed SVD; the audit does not claim a second independent rank calculation. The full AUDIT.json, script, stdout/stderr and outer receipt are preserved in fit-shared.tar.xz.

Passing these consistency checks establishes that the declared stored fit and selection agree with the calculation. It does not establish held-out quality, an information-theoretic optimum, general agent imitation, proof-of-useful-work or foundation-model emergence.

## Lossless reconstruction

ARCHIVE_INDEX.json describes thirteen archives: twelve seed/law parts and one shared part. Their total compressed size is 40480136 bytes. The original fit itself is 44196711 bytes before these archive containers. Compression and index creation took 12.97404959704727 s.

Every archive has a separate MEMBERS.json with all original member paths, sizes and SHA256 values. The twelve numerical parts each contain 86 members. The shared part contains 23 members: the remaining original fit files, outer logs, the full audit and its logs, and the exact audit/archive scripts.

Extract all thirteen archives into the same new directory. They reconstruct fit-attempt-01 and its separate outer/audit directories. Verify every member against the corresponding MEMBERS.json, then verify the fit directory against CANDIDATES.json. Each original fit member appears exactly once across the archive partition. No array was refitted, rounded, omitted or recomputed during packaging.

The archive Git blob IDs were calculated from the original native bytes before transfer. Uploaded blob IDs must match those values exactly. Twelve archives were transferred through bounded connector reads. One archive was successfully uploaded through the native host's existing authorized GitHub CLI session, with original-byte SHA256/Git SHA checks and remote API readback. A subsequent native POST returned HTTP 401; that session stopped, its original response/logs/terminal state are retained, and the remaining files used the already-authorized connector. No branch update, credential export, credential replacement or new login was performed by that transport. Transport failures/read retries do not represent additional scientific fit attempts.

The twelve numerical tar.xz assets exceed the repository's ordinary 512000-byte blob policy. Their exact paths need the repository's existing intentional-asset exception mechanism; the threshold and policy scripts are not changed.

## Independent evaluation boundary

The frozen evaluation protocol will generate the declared new holdout only after the full fit has been published and the exact fit commit recorded. It evaluates 576 selected heads with no new fitting or candidate selection. The sealed normalization and selected lambda for every grid remain fixed. All fixed comparisons and failed quality gates must be retained; this directory must not be presented as if those future evaluations had already passed.
