# Original4324 single-row implementation draft

The mathematical family was reviewed at private-ci commit
0438241fa4f91e9857fddcac73f63a183b987548. This draft makes its source-only norm
screen and partial native arithmetic concrete. It changes no coefficient
family, row-selection rule, beta box, safety definition or quality threshold.

## Source identities and current state

Native research source:
TrillionniumFoundation/hepta-runtime commit
7693fff1921fecf38fce40818b9b3f081c477b93, based on
1eaaf500e4cbe026ad17dbe411c2ae59ba6ed414.

Relevant files are src/mcp/weight_semantic/partial_row.rs,
src/mcp/weight_partial_row.rs, examples/weight-partial-row-research.rs,
their two sibling test files, and docs/weight-original4324-partial-row.md.
Only the two module declarations and a scope clarification modify existing
files. No MCP route, artifact owner, production guard admission or active
pointer is added.

At this draft identity: all eight Git files were read back byte for byte;
format/build/test and scientific execution have not occurred. Later formatter
or qualification fixes require a new source identity and a retained diff.
A source fingerprint does not replace actual binary, library or FP receipts.

The exact Python source normscreen.py and PROOF.md are in this directory.
PROTOCOL.design.json intentionally refuses execution. The original checkpoint
and complete overlay SHA are pinned there; no state or private parameter
arrays are committed here.

## Partial arithmetic and counts

For N=59,256 old development states:

| Phase | Hidden dots | tanh | Head folds | Head bias additions | sigmoid |
|---|---:|---:|---:|---:|---:|
| Common analytic row | N | N | 0 | 0 | 0 |
| Selected-row readout, old parity plus new | 0 | 0 | 8N | 8N | 2N |
| One represented beta point | 0 | 0 | 0 | 3N | N |

The two latter phases also each serialize three Q biases once. Common-row
evaluation performs N separate affine bias additions. No complete encoder is
called by this helper. Counts are actual requested/returned primitives;
malformed, nonfinite and timeout prefixes are retained.

This **replaces the earlier nominal4N partial-head estimate with8N**, because
the implemented helper recomputes the four old heads to verify captured native
word parity before using the candidate dots. It is an explicit additional
check, not an uncounted model or an alternative endpoint.

The final full qualification is planned to encode both the old and the one
candidate model on all N states before the owner roundtrip, which independently
encodes both models again. Its cap therefore becomes4N full body encodes and
16N full readout folds, rather than the earlier nominal3N/12N. Together with
partial planning this is at most24N=1,422,144 head folds and193N=11,436,408 tanh
calls. These are conservative planned counts, not results. The actual full
qualification exporter/driver remains to be concretized and frozen; any
different reuse must change the count plan before execution.

Influence bounds over48 rows×3 Q heads×N states are additional arithmetic,
not neural forward calls. Row selection uses only the predeclared conservative
Q perturbation bound, then exact parameter norm, then row index. It does not
use candidate value outcomes to rank rows.

## One-point and failure semantics

The prior phrase “minimum-|beta| endpoint” means the minimum absolute
**represented point** in the chosen certified interval; zero may be an
interior point. The deterministic inner-else-outer choice and directed
rounding are unchanged. There is no post-outcome ULP nudge or second row.

The helper preserves actual serialized nested bias addition, original48-term
fold, original sigmoid and true first-index tie. A synthetic control explicitly
shows beta=1/8 collapsing a continuation near-tie and changing the winner.
Real-arithmetic ordering is not substituted for that actual program.

A word mismatch completes its diagnostic rows with the distinct mismatch
status. It cannot pass the subsequent current-program identity gate. A normal
calculation result never establishes all-state noninferiority.

## Execution dependencies and budgets

No scientific family execution occurs until the complete current131 trace
exists, including current bank9, all hidden/head/score words, complete State
keys, all normalized branches and endpoint Bands, and the exact release
binary/ROG library/FP identity is sealed. Old08 lacked bank9; it cannot be
silently supplemented.

The source-only normscreen has30 CPU/90 wall seconds and512MiB/1MiB output.
The later combined influence/partial/interval planning budget remains180 CPU/
360 wall seconds/2GiB, with each of at most three helper processes capped at
60s cooperative wall and its own bounded JSONL extents. Outer requested/
receipt records and process-group cleanup are mandatory in the concrete driver.

Complete candidate serialization, independent full value validation and the
single original4324 owner candidate/inverse require a separate source-bound
budget before execution. None is implicitly authorized by a partial result.
No second scientific point, alternate kappa, new world, fresh512 or final1024
access is introduced here.

NDU accounting includes all setup, partial/full arithmetic, value validation,
artifact restoration and changed decision occupancy. Same architecture does
not imply zero incremental cost or equal visited decisions. Missing actual
prices/context remains Unpriced.
