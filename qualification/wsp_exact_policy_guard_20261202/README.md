# Exact finite-DAG policy guard

This standalone Rust qualification implements a policy-improvement check over an explicitly supplied finite weighted DAG. It neither mutates a neural checkpoint nor authorizes an external action. Its value guarantee applies to the supplied model, with its declared terminal values, transition weights, and edge fees.

## Contract

For baseline policy pi, compute all baseline values backward in topological order:

`Q_pi(s,a) = r(s,a) + sum_j w(s,a,j) * (V_pi(j) - fee(s,a,j))`.

The proposal guard takes the supplied proposal action when its exact `Q_pi` is at least `V_pi(s)`, and otherwise keeps the baseline action. Equal values preserve the proposal. The module also evaluates the unguarded proposal, one greedy improvement against `Q_pi`, and the full Bellman optimum as separate comparators. Greedy and Bellman ties choose the first legal action in ascending action-ID order.

The two improvement policies are each guaranteed to be at least as valuable as the baseline at every state. Neither is guaranteed to dominate the other, or to dominate the unguarded proposal. The Bellman optimum dominates all supplied legal policies under the same model.

## Proof

Let `a'(s)` be the guarded action and `A(s)=Q_pi(s,a'(s))-V_pi(s)`. The guard makes every A nonnegative. By subtracting the baseline value equation from the new policy equation,

`D(s) = A(s) + sum_j w(s,a'(s),j) * D(j)`.

The graph is acyclic and every weight is nonnegative. Backward induction therefore gives `D(s)>=0` at every state. If `rho` is the forward weighted reachability measure from a fixed root, the same identity gives

`V_pi'(root)-V_pi(root) = sum_s rho(s) A(s)`.

The implementation verifies this equality with exact dyadic arithmetic. Row normalization is not required for this algebraic result; calling the values probabilities requires an additional model contract. It does not guarantee outcomes under an unknown or changed physical process.

## Numerical and resource scope

Finite IEEE binary64 input words are interpreted as exact dyadic constants. The vendored arithmetic module performs integer operations, with a 32,768-bit magnitude/exponent limit, three million attempted operations, and 150 million limb iterations in this driver. A resource refusal is an execution failure, not a mathematical finding that an edit is impossible.

Inputs are bounded to 16 MiB, 4,096 nodes, six legal actions per node, and eight edges per action. Child indices must strictly increase, action IDs must be ordered and unique, and policies must select legal actions. Nonfinite inputs, negative weights, backward edges, trailing bytes, and source-identity mismatches are refused before a result file is created.

The driver checks three caller-supplied source identities against the carrier header. The outer owner must additionally authenticate the complete carrier bytes and their construction from the original graph and policies. This qualification driver is not an authenticated MCP session, an edit transaction, or an adoption gate.

## Run the self-contained controls

```sh
rustc --edition=2021 --test main.rs -o policy_guard_tests
./policy_guard_tests
rustc --edition=2021 -O main.rs -o policy_guard
```

The controls cover a wrong-continuation counterexample, an adverse change hidden by ordinary binary64 rounding, a weighted branching/fee identity, and rejection of negative weights or backward edges. They use synthetic values only. The historical draft banner in the unchanged arithmetic source is retained as source provenance; it does not describe the status of this wrapper.

The binary carrier starts with `HPVG0001`, three 32-byte identities, a little-endian u32 node count and root, then each node's baseline/proposal/count bytes. Each action contains ID, F64 terminal word, edge-count byte, and child-u32/weight-F64/fee-F64 records. This is an experimental qualification format.
