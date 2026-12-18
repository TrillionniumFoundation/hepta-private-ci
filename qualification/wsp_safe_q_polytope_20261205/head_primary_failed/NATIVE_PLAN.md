# Six fixed head masks of the accepted safe Q edit

This final source protocol follows the retained pre-execution draft and exact
head partition. The masks and their order remain WAIT only, READ only, REPAIR
only, without WAIT, without READ, without REPAIR. Their changed-word counts are
40, 29, 10, 39, 50, 69. Use original trained 608e and frozen full edit 325a;
copy selected F64 words from the full edit, and all other words from original.
No optimization, random draw, quality-dependent candidate choice or new data.

Preparation first verifies SOURCE_PLAN and constructs all six JSON files in a
new directory, then freezes their exact SHA, full reader source/binary, original
TRAIN64 schedules, reference, old feature responses, and the existing complete
full-edit response streams into PLAN.json. It performs zero native calls. Only
a later invocation bound to that exact PLAN SHA may execute the experiment.

The unchanged actual reader is binary 136cff88894084be49d93dbe04dfc296f7c86a5f8ad5fdd5a67f862793b44adf,
source implementation 67213cb881d05ba45abe67b4384d359c095f91f305aed69e54e414d873dba24b.
For each of the six candidates use all 64 original TRAIN schedules in exactly
32 fixed ordered pairs. Retain all six results, including every harmful state
and negative root. Total 192 calls / 384 worlds / 175,290 states if complete.
There is no invocation of the deployed controller or production artifact owner.

Preserve candidate request/response streams with lossless gzip and SHA of the
uncompressed bytes. Each returned state, old scores, legal mask, branch, fee
word and endpoint is checked against retained native features. Recompute the
candidate Q scores through the same binary64 multiply/sum/bias order; verify
the protected terminal score words and exact native tie rule. Independent
Fraction DP reconstructs the baseline and each new policy, including coupled
advantage-plus-successor differences and common-posterior terminal differences.
The root interval must be contained in the native interval as a sufficient
verification gate; a failure is retained, not explained away by loosening it.

Additionally compare each ablation to the existing full edit without another
forward: read its already qualified 32 response streams, verify the same graph,
replace only the comparator action map, and run the same independent DP. These
versus-full numbers are explicitly cached-map independent results, not a new
native comparison call. Full policy-value safety and membership of the
baseline one-step safe set are separate fields. Neither average improvement
nor a low violation loss substitutes for all-state preservation.

Resource admission: initial free disk at least 1 GiB; the parent coordinates
this with other jobs' promises before the execute call. One CPU quota, 2 GiB
memory, parent CPU limit 300 seconds, cooperative batch wall check 420 seconds;
outer supervisor 480 seconds to retain a failure receipt. Parent CPU does not
bound the sum of all child CPU. Child limit 1 GiB / 35 CPU seconds / 40 wall
seconds and 8 MiB per stream; each child is reaped. Evidence cap 768 MiB,
64 MiB reserved before every new child for temporary streams, compression and
final metadata. No dispatch after a budget failure; no replacement mask or
partial-favorable-cohort claim.

Preparation itself is one separate create-only CPU job with no model calls.
The later evaluation is one scientific execution; a failed preparation is
not hidden as a successful model run. Source and input hashes are checked
again on exit. This post-hoc mechanism experiment tests six specific head
subsets only, and is not evidence of minimum L0 edits, new holdout performance,
general NDU utility or market safety.
