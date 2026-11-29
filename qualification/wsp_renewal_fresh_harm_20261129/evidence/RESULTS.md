# Two observed confirmation harms: exact mechanism

The once-only post-hoc diagnosis explains each observed active-set loss with one shared-Q ranking change on a state that was already reached by the parent policy. All exact policy-difference, terminal-reward and edge-expense identities agree with the original saved confirmation certificate. No new world or candidate was produced.

| Case | First old-occupied flip | Parent score margin | Edited winner margin | True old-policy advantage of edited action | Total utility change |
| --- | --- | ---: | ---: | ---: | ---: |
| fit11, IID world2, tick4 | READ to WAIT | .00036950149893241746 | .0001516689614996236 | -.13937478200879347 | -.06304223802716453 |
| fit23, OOD world3, tick2 | WAIT to READ | .0006120072284258038 | .0001367414244288767 | -.12486109037482342 | -.12486109037482342 |

The first flip is reached with mass .45232169778882275; the second with mass1. Multiplying each mass by its true old-policy advantage gives the entire observed loss. The V2 head causes the same first-case action flip, with new winner margin .00015055765594892967. The Belief row and terminal scores stay unchanged. REPAIR is illegal at both key nodes and is excluded by the actual action mask even if its raw score is large.

## Reward and fee attribution

For fit11, READ to WAIT reduces expected fees by .013569650933664705 but loses .07661188896082924 in expected terminal reward. For fit23, WAIT to READ adds .07452812712986462 in expected fees and loses .05033296324495879 in expected terminal reward. The latter worsens both terms; the former sacrifices more reward than it saves in fees.

The policies newly reach2 and24 states respectively. The total negative old-policy-advantage contribution from those newly reached states is exactly zero in both cases. It would be incorrect to attribute either loss to an additional bad decision at a newly reached node. Each graph has exactly one reached negative-advantage node, the first flip described above.

These observations show the concrete transfer failure of the developed GEN protection: a small change in a shared Q readout crosses a small predicted action gap in an unprotected confirmation world, while the true consequence of choosing the other action is much larger. They do not establish that every failure has this cause, or that representation aliasing, a mathematical operator bug or changed Belief caused these two losses.

## Execution and retained failure

The independently reviewed diagnostic source was frozen before execution. The original evaluation did not retain scores, so this separate diagnosis made exactly5 cached-H single-row head calls, zero hidden/encoder calls, zero loss gradients and zero edits. It used4 exact reverse policy passes,4 exact occupancy passes,2 whole-graph selected-advantage passes and4 direct payoff checks. Four reverse passes produce12 value outputs; reward and expense are propagated, and net value is their difference.

The scientific child exited0. External child CPU was .243534 seconds and wall time .476616252 seconds. The wrapper saved its durable result receipt and then failed while printing a final status event because a duplicate keyword was supplied. Its exit1, original traceback and both receipts are preserved. The model diagnosis was not repeated to hide the wrapper error.

The original 23,886-byte diagnostic RESULT has SHA-256 4eb3639371de1c67bf98059bbf7c085d3f587fdd44e8dc915b888a1649e16267. Complete state-level contributions, raw states and six-score vectors remain private. The public aggregate retains action/margin/payoff scalars, work, hashes and limitations. Original confirmation results and heads are unchanged; this explanation is not a new confirmation or a successful repair.
