# Bounds from the existing complete-proposal summary

**Under a hypothetical value of one per exact call, offering every complete proposal breaks even at an average wrong-call loss of about 0.293.** At one unit of loss per wrong call the net score is −3,020, before any processing overhead. At four units it is −15,827. No user accepted an action in this study. The numbers describe agreement with a simulated teacher under fixed prefixes. There is no observed service outcome, authenticated beneficiary, production authorization or payment.

The [plan](PLAN.md) was locked at 89960e0591284126e8004c0ebf5253108d04cd51 after the parent results were known. Only the preceding [plan](../PLAN.md), [scoring program](../score.py) and [aggregate](../results.json) are used as evidence. The [calculator](aggregate.py) checks the source digests and all 16 fixed route ledgers. The [receipt](summary.json) reports the original primary. No new dialogue, reranking, model fit or tool execution enters this calculation. Historical comparison passed and quality failed.

## Reconcile the observation units first

There were 24,363 decisions, including 7,666 actual calls. The primary completed 5,518 proposals. Of these, 1,249 matched exactly, including 44 empty objects and 1,205 nonempty objects. The 4,269 wrong completions include 952 extras when the teacher made no call, and 3,317 errors on actual calls. A total of 3,100 actual calls had no complete alternative, consisting of 2,083 misses and 1,017 incomplete proposals. Another 117 incomplete objects occurred on reply positions. These counters overlap with the error ledger.

The scoring program decides a wrong method or key set before it checks for missing values. Of 1,017 incomplete true-call proposals, 593 appear under missing values and 424 already appear under method or key errors. All 1,487 wrong-value errors have complete objects. That leaves 1,830 complete method or key errors. Call the number of complete method errors x. Then 0≤x≤668 and 0≤1,830−x≤1,586. Consequently x ranges from 244 to 668, and complete key errors range from 1,162 to 1,586 in reverse order. Each endpoint is feasible for this ledger. Adding the two maxima double counts incomplete proposals.

## Utility sensitivity on this fixed population

One correct normalized object is assigned one unit in the main scenario. All other coefficients here are hypothetical, including any charge set to zero for a sensitivity check. Let h be a uniform loss per incorrect complete proposal. The score against offering nothing is 1,249−4,269h. Giving no value to correct empty objects moves the break-even loss from 1,249/4,269 to 1,205/4,269, approximately 0.282. The gain with h=1/4 is only 181.75 units, which an additional aggregate charge above 181.75 would erase.

| Scenario | Absolute score | Relative to offering nothing |
| --- | ---: | ---: |
| h=0 | 1,249 | 1,249 |
| h=1/4 | 181.75 | 181.75 |
| h=1 | −3,020 | −3,020 |
| h=4 | −15,827 | −15,827 |
| h=1, no value for correct empty objects | −3,064 | −3,064 |
| Wrong method or extra costs 4, wrong key or value costs 1 | [−7,880, −6,608] | [−7,880, −6,608] |
| Same severity plus 1/20 per offered object and 1/100 per decision | [−8,399.53, −7,127.53] | [−8,399.53, −7,127.53] |
| h=1, missing a needed service costs 1/10 | −3,330 | −2,563.4 |

In the last scenario an actual call with no complete object incurs 1/10. An incorrect delivered object already carries the complete error loss. The hypothetical comparator offers nothing and incurs 766.6 units of missed service. In the fee scenario the comparator does no processing. These are alternative definitions of the accounting unit. Actual fee, causal effect and net value remain unknown.

## How much could a filter possibly recover?

For k selected from P=5,518 complete objects, the number correct lies between max(0,k−4,269) and min(k,1,249). The nonempty correct count lies between max(0,k−4,313) and min(k,1,205). Correct nonempty objects form a subset of all correct objects. Both upper bounds can be attained simultaneously by selecting those objects first. Both lower bounds can be attained in the reverse order.

The parent diagnostic requires at least 80% precision and at least 10% recall against all 7,462 nonempty calls. For any favorable assignment this requires at least 747 selected objects and at most 1,561. At every integer count in this window some assignment succeeds. No positive count guarantees success regardless of which objects are chosen. With the loss set to four, the score ranges from −2,988 to 747 at k=747 and from −6,244 to 1 at k=1,561. The upper endpoints assume a selector knows which objects are correct. The aggregate supplies no such selector.

The original paired dialogue resampling concerned different contrasts and outcomes. Totals cannot recover the alignment of each new utility term by dialogue, its paired variance, or the effect of an actual intervention. The same accepted count could represent many different group allocations. Agreement with a normalized teacher object does not establish that an offered operation is valid, benefits a person or would improve future history. The fixed exposed dialogues cannot be treated as additional independent evidence.

## Local replication

Use the public data-independent calculator in Trillionnium-Chain at qualification/trajectory-useful-learning/public_outcomes.py. Its SHA-256 is pinned in the private code. The public module has no private input paths, examples or loaders. Run the commands from this experiment's parent directory, with PUBLIC_ENGINE set to that local file. Do not copy this report or its inputs into the public tree.

~~~bash
python3 -B -m unittest utility.test_aggregate
python3 -B utility/aggregate.py "$PUBLIC_ENGINE" | cmp utility/summary.json -
~~~
