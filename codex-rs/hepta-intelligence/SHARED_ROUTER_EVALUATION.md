# Share one immutable router across bounded route policies

`CellCircuitRoutePolicyV1::evaluate_routes_shared_router(&policies, &batch)`
accepts 1–32 already constructed policies. Before invoking any native head, it
checks that every policy contains the same complete `CellHeadV1` router value.
Matching cell names or caller-declared hashes alone do not satisfy the check.
Empty/oversized groups fail with `BranchCount`; a router mismatch fails with
`DecisionBinding` even if evaluating the first router would itself fail.

The function evaluates the common router exactly once. Its immutable native
output, including action/value/uncertainty and abstention, is shared by the
resulting decisions. The batch-roster digest is also calculated once. Each
policy retains its own frozen candidates, schema declarations, margin rule,
edges and abstention edge, and creates its own original decision digest. The
returned order is the input policy order. Complete decisions are equal to those
from a loop of the original `evaluate_route` calls on the same policies/batch.

Both entry points use a private decision-construction helper. There is no public
logit/output injection interface, and no child executes during routing. A
strict-margin policy can abstain on a tie while a greedy policy sharing its
router selects the first frozen candidate. Native uncertainty abstention still
applies to every policy. Invalid native batch bindings and router outputs retain
their existing errors.

The host must still durably record each route before calling that policy's
`evaluate_selected`. A decision cannot be transferred to a different policy,
request, feature value or roster. Sharing numerical inference neither shares
effect permissions nor establishes source currentness, publication authority,
topology adoption, or compatibility of separately learned feature spaces.

For P policies and a router with A affine outputs over D features, this removes
P−1 duplicate router evaluations. Full router equality checks, policy-specific
selection and decision hashing, roster handling, and any selected child work
remain. Equality checks can still inspect parameter values, so this API alone
does not establish a wall-time speedup. End-to-end timing needs the complete
physical execution path and its retained evidence.
