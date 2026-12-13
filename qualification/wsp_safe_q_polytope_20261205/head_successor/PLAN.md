# Exact cached-pair lookup correction; all six primary candidates retained

The original sealed experiment stopped after two actual reader calls because
its cached full-edit comparator filename used the first schedule ordinal.
Those retained full-edit files are numbered by pair index (00..31), whereas
the feature extraction uses even schedule ordinals (00,02,..62). The graph
identity gate rejected the mismatched comparator. The primary remains FAIL;
its source, plan, actual requests/responses, exit statuses and result are kept.

This separately sealed successor changes no candidate, mask, schedule, law,
margin, interval gate, budget or statistical objective. It maps each pair's
ordinal tuple through the frozen full-edit RESULT call record to its pinned
response path, instead of inferring a path from a number.

The primary's two reader processes both exited zero and were reaped; their
complete request and response byte hashes are retained. The successor reads
those two compressed streams, checks exact decompressed hashes and identity,
and requires its newly reconstructed requests to match the original bytes.
It does not dispatch these two requests again. It then sends the remaining
190 of the same 192 predeclared evaluations exactly once, completing all six
fixed candidates and all original TRAIN64 schedules if every gate passes.

All original model and source inputs plus the preserved primary plan/result
and reused compressed streams are pinned into the new plan. The unchanged
Fraction DP and score/graph verification are rerun over the two cached outputs.
The entire old failure cannot be relabeled a successful primary run; the
final report must say two reused actual evaluations plus 190 new calls.

The same resource contract holds: one CPU, 2 GiB memory, 300 parent CPU seconds,
420 cooperative batch wall seconds, 480 supervisor allowance, 768 MiB evidence
cap and 64 MiB per-request reserve. The evidence cap includes the two reused
streams, and initial free disk must be at least 1 GiB. Source correction was
made after the integrity failure only; no quality outcome selected another
candidate, threshold, head subset or schedule. There is no refit, new draw,
live adoption, Runtime owner action or repeat of a completed native evaluation.
