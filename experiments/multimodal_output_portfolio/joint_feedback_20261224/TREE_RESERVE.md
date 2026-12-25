# New recordings of known people for the frozen tree policies

The tree optimizers used the 384 examples per training person drawn by
[pooled_data.py](pooled_data.py). Transfer to the other four people used
768 per person. Keep exactly the unused complements of these draws in
each group. Check that reproducing the original ordered draw gives the
same bytes. Expect 11,732 and 796 additional recordings. No data from the
nine-person test. Previous unrelated model studies used recordings of
these 24 people and the results on the first draws are known. This
experiment tests policy stability on new recordings for these fits,
without claiming new subjects or external confirmation.

Freeze the following before computing any tree policy score on either
complement. Initial weights, 24 final networks, six fitted nominal controls
(including both calendars and fixed fractions), two endpoints, nine paired
robust controls, all prices, initial endowments, statistics and cutoffs
remain unchanged. Never pick a network or a stress level.

* Primary contrasts per group are the empirical recursive optimum and the
  unknown-target 1/512 policy, both relative to all-on. Report all other
  contrasts, including unchanged schedules. Use equal weights on people
  within each group, then on records within person. Compute one recursive
  root for each fit and average the 24 paired changes. Also report means
  and extremes of the individual CE differences after averaging over
  models within person. Keep robust change on its actual scale and cost.
  Inspect head losses by the same observation weights. No significance
  test treating networks as independent people.
* Replay the original draws with equal weights before computing their
  complements. Check CE on the previous policies. Require public prefix
  coverage for all actions, both exact margins, nonnegative trades and
  the same weights for all policies. Report missing support explicitly.
  Use model and book predictions only on the registered information.
* Report per-group decomposition replacing the frequency of the entire
  fourth-date history in the fitting data, followed by changing conditional
  outcomes. This partition applies to a fixed training policy and all-on,
  evaluated on the same book. No fitting, leave harmful policies visible.
