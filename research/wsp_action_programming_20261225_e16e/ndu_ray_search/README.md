# Exact NDU search along frozen weight-edit directions

This experiment turns a previously unsuccessful local edit into a useful finite-development policy by selecting its scale with the complete trajectory objective. It retains the failed raw fits and gives the Adam directions the same search algorithm. The scientific inputs are the existing E6 checkpoint and 177 exposed worlds; the independent transition law is another evaluation law on those worlds, not a fresh holdout.

## Method

The continuation head has 159 editable parameters, arranged as three rows over 53 fixed features. For a frozen direction D, consider delta(t) = t D on [0,1]. Each legal continuation score is affine in t. STOP, PUT and CALL are fixed. We construct each state's exact upper envelope using the binary64 words as exact dyadic numbers, retain the first-index tie rule, and merge all state events into a complete sweep. Full equal-world payoff distributions determine pooled CVaR95 and J = mean - CVaR95/4 - calls/100.

Every state action changes at its event, including currently unreachable states. A world distribution is recomputed when an action changes at a previously reachable state. This is sufficient: any newly altered root trajectory has a first changed action on a previously reachable prefix. Simultaneous events are applied as one batch before recomputing the affected world.

All exact internal tie points contribute to the reported theoretical unconstrained ray optimum. Installable candidates are only open-cell midpoints and endpoints 0 and 1. The four candidate rules maximize NDU over those representatives, optionally enforcing the four budgets against E6, the actual zero159 parent, or both. This is not a constrained optimum over excluded tie points. The tie break is the smaller representative t, not a claim about the smallest real norm inside an open cell.

The rounded candidate words are frozen and norm-checked before the original single-state binary64 forward runs. The evaluator then freezes actions before computing complete PMFs under both laws. All 18 retained program labels across direct and Adam searches had zero action mismatches on all 80,425 augmented states. Duplicate labels remain visible: direct has 10 labels but three distinct arrays; Adam has eight labels but four distinct arrays.

## Development results

The table uses learned-law results and the unconstrained maximum-NDU representative for each direction. All four checks mean payoff does not fall, loss CVaR95 does not rise, calls do not rise, and NDU strictly improves. Numbers are display values; comparisons use exact fractions.

| Policy | Mean payoff | Loss CVaR95 | Calls | NDU | Both parents, both laws |
|---|---:|---:|---:|---:|---|
| E6 | 0.2041383001 | 1.2177112185 | 4.4358739611 | -0.1446482441 | Reference |
| True zero159 parent | 0.2173274361 | 1.2013929745 | 4.5804070481 | -0.1288248780 | Reference |
| Root direct ray | 0.2235341447 | 1.2013293872 | 4.5603914566 | -0.1224021167 | Fails E6 calls |
| Full-support direct ray | 0.2289772675 | 1.1993241189 | 4.2037095516 | -0.1128908577 | Passes all four |
| No-extra-feature direct ray | 0.2267971884 | 1.1979841656 | 4.1895752010 | -0.1145946050 | Passes all four |
| Root Adam ray | 0.2185819939 | 1.2030437944 | 4.5648391314 | -0.1278273460 | Fails E6 calls and parent risk |
| Full-support Adam ray | 0.2247196556 | 1.1967204222 | 4.1878157581 | -0.1163386075 | Passes all four |
| No-extra-feature Adam ray | 0.2217923845 | 1.2009038618 | 4.5452048569 | -0.1238856296 | Fails E6 calls |

The full-support direct ray uses t approximately 0.4695848813. Its raw t=1 fit had NDU -0.1566548558. Scaling is therefore part of an explicitly new global-objective experiment, not a retrospective replacement of the original negative result. The no-extra-feature direct ray is slightly worse in NDU but also passes the finite comparisons, so these data do not establish that the extra four features are necessary for any improvement.

The matched Adam experiment was frozen after the direct results became known. It reuses the same sweep implementation and the original six-arm endpoint fits; this chronology is part of the record. The direct result has higher mean and NDU than the matched full-support Adam ray on this development set, whereas Adam has lower CVaR and calls. There is no uniform dominance claim.

## Cost and verification

The three direct fits took 0.063159 CPU seconds, versus 2.570040 for Adam, but the full ray search took 113.355500 versus 88.535287 CPU seconds. Their separate binary64/full-PMF evaluations took 27.027083 versus 32.515814 CPU seconds. The sum of those branch-specific stages is 140.445742 versus 123.621141 CPU seconds. The complete workflow is not 40 times faster; shared preparation, original evaluation, failed cloud setup, review and native integration are additional costs.

Direct search compiled 241,275 state-direction pairs, 53,500 state switch events, 48,026 internal event positions and 48,029 open cells. It recomputed 1,198 affected-world distributions. Exact arithmetic refers to the declared finite dyadic affine model and rational PMFs. Binary64 execution agreement is separately observed on the enumerated states.

The independent reviewer uses a full-CDF quantile and variational CVaR calculation, rather than the original tail-mass implementation. It checked all 156 direct-ray and 132 Adam-ray aggregate metric identities, both-parent budgets, parameter pins, action bytes and learned-search identities. Review files are in the adjacent `action_independent_review` directory. The code review and six targeted tests include an independent all-pair partition oracle for 343 three-line cases and a simultaneous ancestor/child event that changes reachability.

## Reproduction

Authorized private risk159 inputs and the frozen ACTION_FIT.zip are required. The public repository contains source, protocol identities and aggregate reports; no raw weights, features, worlds or PMFs are included.

```sh
python3 -B search.py --reference private-inputs/risk159 --fit private-inputs/ACTION_FIT.zip --output direct-search
python3 -B evaluate.py --reference private-inputs/risk159 --fit private-inputs/ACTION_FIT.zip --search direct-search --output direct-evaluation
python3 -B matched_control.py --help
python3 -B -m unittest discover -s . -p 'test_*.py' -v
```

`MATCHED_ADAM_PROTOCOL.json` fixes the three Adam directions and their resource limits. `EVALUATION_PROTOCOL.json` fixes actual-forward evaluation. Search CPU/wall limits and preserved failures are part of the original protocols. This experiment uses no model backpropagation; its directions originated from either explicit derivative-based convex solving or Adam surrogate optimization. The ray stage itself uses no gradient steps.

The mathematical optimum is limited to the specified rays in this finite real-affine problem. It does not solve the entire 159-dimensional problem, certify all floating-point programs, improve the production Laya checkpoint, or establish future-market profitability. Subsequent fresh-world evaluation is a separate frozen experiment and cannot change these candidates.
