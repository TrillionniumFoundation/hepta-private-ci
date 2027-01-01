# Information latency of the shared-clock cascade

Let z_l[k] be layer l's state after macro interval k, with initial states z_l[0] fixed independently of the input. The implemented clock is

- z_1[k] = F_1(z_1[k-1], a[k]);
- z_l[k] = F_l(z_l[k-1], M_{l-1}(z_{l-1}[k-1])) for l>1.

All controls read the same interval-start state. Holding those controls while the cells advance allows the layers to advance concurrently.

## Finite causal cone

For every l>=1, z_l[k] depends on external observations only through indices j<=k-l+1. Consequently

$$
\frac{\partial z_l[k]}{\partial a[j]}=0
\quad\text{when }j>k-l+1.
$$

For l=1 this follows directly by induction in k. For l>1, the old same-layer state contains inputs only through k-l, while the old lower-layer state contains inputs only through (k-1)-(l-1)+1=k-l+1. Their composition establishes the claim by induction on k and l. The derivative statement follows from functional independence, including at the C1 contacts. This is a finite causal cone, not a claim that every permitted earlier input has a nonzero derivative.

A final observation a[T] can first affect the top state of an L-layer network at interval T+L-1. The architecture therefore has L-1 intervals of pipeline latency. To give the final representation access to all T observations, use T+L-1 physical intervals, explicitly declaring the L-1 post-input controls.

## Fixed two-layer experiment

With eight original observations and two layers, the declared candidate uses one appended zero-valued external input, giving nine physical intervals. The final features come from top state z_2[9]. The eight history features are z_2[2],...,z_2[9], flattened in time then cell/channel order. Each six-coordinate message gives 48 history coordinates.

The zero input is an explicit settling control, not a ninth measured sample. For dt=0.8, the model runs for 7.2 time units. Count all nine intervals in the HCSN operation and elapsed-time ledger. Reservoir and raw-input baselines retain the declared eight actual observations; the extra HCSN interval is an architectural cost, not a hidden common preprocessing step.

A synthetic qualification must verify exact zero dependence of top step 8 on input 8, nonzero dependence in the chosen step-9 fixture, the feature slicing order and the 8+1 input construction before any data fitting. These are additional checks of the experiment wrapper. The frozen cell and network source remain unchanged.

Reading lower-layer endpoints from the current interval would remove this latency but define a different hold rule and derivative graph. It cannot be substituted into this shared-clock experiment under the same protocol.
