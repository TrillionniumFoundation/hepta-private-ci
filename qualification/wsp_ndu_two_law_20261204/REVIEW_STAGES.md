# Proposed review and commit stages

No commit or publication is performed by the packaging step. These are proposed
boundaries for the parent reviewer. All changes are confined to this qualification
directory; no Rust/product source, build gate, or existing qualification changes.

`AGENTS.md` asks for changes below 800 handwritten lines and exploration of
smaller coherent stages. The new portable checker, owner readback, and navigation
documents together stay below that limit. Exact counts are generated in
`SOURCE_STATS.json`. Frozen source is copied mechanically and separately counted;
it is not silently relabeled as newly tested product code or machine output.

| Stage | Coherent review surface | Main source lines |
|---|---|---:|
| 01 | Existing cost-only objective, original failures and four retained responses (`00_parent`) | 558 frozen Python |
| 02 | Environment/decoder source provenance and fixed reference (`reference`, except table verifier) | 797 frozen Python |
| 03 | v1 policy-switch proof and independent arithmetic (`01_v1_policy_proof`) | 583 frozen Python |
| 04 | v1 LP implementation, gradient implementation and native provenance (`02_v1_weight_edit`) | 595 frozen Python |
| 05a | Failed initial environment-evaluation attempt, unchanged | 357 frozen Python |
| 05b | Successful environment evaluation, independent filtering audit and failures; table verifier | 566 frozen Python |
| 06 | Discovery witness followed by complete WAIT policy/continuous-box certificate | 532 frozen Python |
| 07 | v2 plan/compiler/native evidence and actual-native two-law audit | 570 frozen Python |
| 08 | Paired resource replay and independent parameter/timing reviews | 629 frozen Python |
| 09 | Portable public/owner replay, manifests, archive mapping and navigation | New handwritten count in stats |

The earlier stages preserve chronology, especially the initial native-reader
failure, the environment empty-edge assertion, v1's new-law failures, the discovery
witness frozen into the v2 plan, and the later complete WAIT/native audits.
Stages can be reviewed independently at the indicated boundaries; later imports
and complete public replay become runnable once stage 09 and its dependencies are
present. No partial stage should be advertised as the final two-law qualification.

Within each stage, JSON/logs/native responses and xz details are machine evidence;
Python and Markdown are source or written analysis. `ARCHIVE_INDEX.json` verifies
byte-copy identity, explicitly records compression transformations, and marks the
two derived public views that omit private serialized heads. Omitted private
models/features are recorded in `OWNER_INPUTS.json`, not embedded in JSON logs.

Review order for conclusions: read the two short root documents, inspect the
preserved counterexamples, check the local WAIT inequalities, verify v2 native
identity and exact DP, then read the gradient/timing boundary review. The evidence
does not support market validity, unseen-world generalization, production
adoption, universal BP replacement, or a general algorithmic speedup ratio.

Validation receipts are generated after the pinned payload and explicitly excluded
from the manifest to avoid circular hashes. A reviewer should rerun `verify.py`;
a retained PASS receipt alone is not a substitute for the current replay.
