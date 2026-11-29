# Actual fixed-B Bellman envelope on the original GEN graphs

The cached-only experiment completed all160 original worlds for all five Renewal parents. Exact reverse dynamic programming proves the bound V(V3) <= U_B <= U_all at every stored state. Every gap decomposition has exact zero residual. Original learned terminal-score bits were reused from the authenticated Bank83 score archives; own-law posterior values were not substituted for those scores.

| Parent,32 worlds each | Mean U_all-U_B | Mean U_B-V(V3) | Mean V(V3)-V(parent) |
| --- | ---: | ---: | ---: |
| 11 | 0.0000136620490719358 | 0.11155325654760684 | 0.0011916319495692861 |
| 23 | 0.000025431886151347486 | 0.09150501419422294 | 0.0010502726524911066 |
| 37 | 0.00008856280411802096 | 0.07897403557811664 | 0.00003488885911340661 |
| 53 | 0 | 0.07582541073732907 | 0.0018629192868937525 |
| 71 | 0.00024104175076209184 | 0.11065293880548127 | 0.0001580689385954937 |
| All160 | 0.00007373969802067921 | 0.09370213117255136 | 0.000859556337332609 |

U_all-U_B is zero on149 worlds and positive on11; its maximum is .0032036498205134122. The remaining relaxed gap U_B-V(V3) is positive on146 worlds and zero on14, with median .06963589289224886,90th percentile .22354690743452602 and maximum .43739635509485403. The existing V3 edit improves initial utility on five worlds and has exactly zero initial utility change on155.

The mean V3 gain is about .9089901% of the mean statewise-Q fixed-B relaxation gap from the parent. This is **not** a percentage of reachable improvement for the shared147 weights. The frozen terminal-ranking restriction accounts for about .07791976% of the all-action relaxation's mean parent gap; this is a result about these complete GEN graphs and this relaxation, not a statement that Belief is globally correct or unimportant.

## Meaning of the bound

Each state is allowed to choose any legal continuation or its actual learned terminal-score winner. U_B optimizes those independent choices. An actual shared-Q head, including one in the original radius, belongs to this action family, so its value cannot exceed U_B. But two states can require mutually inconsistent shared-head score inequalities; the upper policy is not automatically realizable. The protected B49 row and the exact represented radius of the existing V3 candidate were separately rechecked.

The next possible question is whether a single bounded shared-Q edit can realize enough of the upper policy to close the value gap. It is not answered by this experiment. No teacher regression or new candidate was run, and no new confirmation was opened. The existing negative fresh-confirmation result remains part of the evidence.

## Cost and authentication

Actual work:160 graph validations over72,374 states;320 supplied-policy DPs plus320 Bellman optimal DPs;640 exact occupancy passes;160 cached-score argmax replays;10 model-file reads,5 protected-field comparisons and5 exact radius checks. All original neural/hidden/semantic counters remained zero. There were no gradients, weight edits, numerical QP solves, new worlds or promotions.

The whole driver used3.27693543 CPU seconds. External child rusage was3.33142 CPU seconds, wall5.630158879 seconds, maximum RSS56,152KiB. The initial launch acknowledgment was UNKNOWN. Recovery used the exact same request, key and scientific output directory; the admitted response retained the same terminal identity. Both the single scientific child and its wrapper exited0.

The private original RESULT is845,706 bytes, SHA-256 a6228f2f541c58ece89cab748a9e1979ff91b4ded0eb1f3b20c066c0bc4feb0f. The82,795-byte metadata aggregate was independently recovered in two version-bound pages and verified against SHA-25656447db946d7b9b9456a38dd90b3f17cff5e6643ad0459bac72798054b52e463. Per-world gap scalars and original graph commitments are provided separately; raw graphs, actual scores, heads and upper-policy arrays remain private.
