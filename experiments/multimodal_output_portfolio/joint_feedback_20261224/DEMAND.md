# Can a portfolio learn when to pay for a measurement during training?

The four diagnostic groups in MOTION_BITS and OPTIONAL_MOTION are known.
In particular, free optional suppression fitted after training lost to always
passing the signal on both development samples. These are explorations.
The separate nine-person panel is closed. Do not open it or adapt to it.

## Training design

Keep the anonymous GRID training draw, two bits, input grammar, measured
outcomes, public risk signs, masks, seeds, cells, optimizers, starts and
192 updates of MOTION_BITS. Each model sees both the coarse (blank) and the
purchased signal when calculating training loss. There is one policy network
for both routes. No changes to prices, original integer budgets, expiry law,
or the original reachable production set. Use one independent request fee
drawn uniformly over 0, 1, 4, 16, 64 and 256 divided by 256 and announced
before date 0. Only exercise if still alive at the third decision date.
Control the same temporary price distribution in both training arms.
At date 2, condition initially on the original history and use the Gate
pricing convention of OPTIONAL_CLOCK. Price t=3 under the actual filtration.
Use the root parameter 0.45 to aggregate over announced fees and starting
histories. In particular average transformed root values before inversion.

For each seed and each leak or paired cell, train the 2 by 2 factorial.

* **Balanced.** At each coarse gate flip a fair coin independent of all else.
  Heads buys and passes the extra signal. Tails declines. Include the fee.
  The lottery resolves within date 2, priced at the current risk coefficient.
* **Optimal.** At each update calculate the exact best deterministic gate
  and post-purchase routing map conditional on that update's weights and
  training tree. Allow suppressing the purchased signal. Differentiate
  through the selected branches. Resolve ties toward declining then passing.
* **Constant** or **recursive** risk in both arms.

All networks have the same width and inputs. Accumulate both counterfactual
forward passes for each method in training. There is no sampling of the coin,
fee or acquisition rule. Training uses continuous production. Use the same
hard Q24 ledger after training. This resolves exercise conditional on weights,
with no presumption of a global optimum over neural weights. Test gradient
branches, missing-history fallback, common-prefix decisions, the two cash and
inventory margins, fixed-risk collapse and direct conditional valuation.

## Frozen comparisons

Fit fee-specific exercise and optional routing maps on training, using each
network's own training risk. Transfer without changing any map or parameters
on the four existing panels. Decline unseen coarse histories, pass unseen fine
bins after purchase. Compare under the same recursive Gate evaluator.

1. Primary factorial comparison of optimal vs balanced training and the risk
   and cell interaction in the optimal deployment menu. Report pooled over the
   six fees and separately. The unit is the model with its own policy, averaged
   equally across matched seeds and families. Report individual diagnostics.
2. Also include the twelve original high-resolution T4 models with identical
   deployment options. Contrast with fixed decline, fixed pay and pass, the
   one chosen statically on training, and mandatory use when purchased. Fixed
   decline and send applied to the same weights are not a substitute for
   the matched high-resolution training control.
3. Report the four losses, production charge, expected observation payment,
   exercise and actual signal use. Report training values from the continuous
   optimizer and after settlement. Do not select a fee, network or arm from
   these diagnostics. No service deployment.

## Compute

Use the same public numerical data only, no network access or raw media in
the program. One T4, at most 15 GiB, budget 540 s. Keep the private checkpoint
for replay. Store only digests, prices, history maps and aggregates on GitHub.
If no job is submitted, use the same program on CPU explicitly.
