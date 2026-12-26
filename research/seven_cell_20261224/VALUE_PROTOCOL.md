# When to fund or stop a proposed split

Separate decision-theory study, no use of any image, V4, or private outcome. Freeze
the decision problem before measuring. The controller may keep a frozen rule at
zero incremental cost. Opening a new candidate costs 128 (32 full reads). It
then observes at most 256 independent Bernoulli events at cost 4 each. Each future
disagreement changes net utility by +28 on a hit and -36 on a miss. The number of
future disagreements, not all deployment decisions, is H. The hypothesis of no
benefit is p <= 9/16. Observation costs and deployment prices are distinct.

* Only admit if the exact five-term evidence mixture (1,2,4,8,12)/16, computed
  from counts with no rounding, reaches 40. Stop at the first crossing. The
  controller may abandon the experiment earlier and may decline adoption.
  No repeated opening after a rejection. Opening, checking, rejection and
  holding all have their actual costs. This is one generation with an allocated
  error probability 0.025.
* Use Beta(6,10), Beta(9,7), Beta(10,6) planning distributions. Evaluate horizons
  16, 64, 256, 1024 and 4096. Solve the finite dynamic program by backward
  induction. Verify the integer HIA recursion against exact rational arithmetic
  including all reachable and unreachable table states. For a rounded policy,
  bound lost expected value, then evaluate its actual value by a distinct
  probability propagation over the same paths.
* Compare against never open, unconditionally open and stop on the same evidence
  threshold or expiry, and fund based on its ex-ante value but never abandon
  early. Report observation counts, net expected utility and cost. With fixed
  p in {0.35,0.50,0.5625,0.625,0.75,0.90}, assess misspecification and false
  adoption using forward probability mass and an independent Monte Carlo check
  on 8,192 paths per p (seed 6122451), paired across methods and horizons.
  Use the neutral prior for this device check. Report the full grid even if
  uncertainty-aware abandonment loses when the candidate really is good.
* Value under the assumed law is the optimization target. No universal
  domination or transfer to the earlier four-view deployment follows. A
  disagreement horizon cannot be inferred from test labels before purchase.
