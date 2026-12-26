# Can a training-only minimum cut transfer to held tasks?

The [hindsight ceiling](../direct_cut/PLAN.md) can see the outcomes on
which it is scored. Here freeze independent tables from training only.
Keep the exact first approved three-byte cue mask, unchanged teacher
cycle, previously exposed public tasks, cost .10, no lexical change and
no new actions. Reconstruct decisions and check their aggregate lock
before held scoring. Store no lookup keys, per-item labels or prompt text.

## Matched learning inputs

Keep each domain's sorted training prefix. Train on its first 4 tasks
per teacher, first 8, first 16, and all training tasks. For each task
all four trials provide y and their paired alternate z. The robust cut
needs only the count of alternate successes per task. Record both
logical labels and distinct archival outcomes reused across policies.
Never include a held key even as an alternate source.

Fit the following deterministic tables with trial weighting, separately
at each size. Every policy must retain on any unobserved input class.
The selected cut is the source-reachable minimum source side, so tied
optional switches are excluded. Input classes may only use these
specific permissions.

1. A cue table for each teacher shared across domains. Primary.
2. One cue table across all domains and teachers.
3. A separate cue table per domain shared across teachers.
4. One cue table per domain and teacher.
5. A teacher-specific constant shared across domains, a separate
   constant per teacher and domain, and a global constant.
6. The opposite domain's same-teacher table alone, with no target
   examples. Never infer a missing class from a test outcome.

Use four training tasks per domain for the primary cap. A single teacher
therefore gets 32 paired trials. Compare to eight local tasks only,
eight opposite-domain tasks only, one teacher-specific constant on the
same two-domain data, and the earlier 32-pair mixed direct comparison
with identical source keys. At eight per domain the corresponding
local and foreign comparisons use sixteen tasks, 64 pairs. Sharing
across teachers requires additional data and authorization. The all-data
comparison retains the unequal domain sizes.

## Evaluation

For each design report training objective, fraction of target inputs
observed in that training class, actual switches, original and alternate
successes, costs, minimum, mean and maximum net gain over within-task
reassignment and comparison to historical full-receiver ceiling. Count
strict UTF-8 prompt matches on the original pairing and maximum matched
switches, including remaining unidentifiable outcomes and worst/best net
bounds when they are unknown. Never use terminal success, the alternate
mask or prompt matching for any choice. For the primary cap require
strictly higher worst-case net score than retention and each of the four
matched comparisons on every panel. Include ties. Evaluate larger
support only as sensitivity. Verify the graph, integer certificate,
score totals, phase-specific CPU and wall time. Freeze training
separately and repeat the full reconstruction twice.
