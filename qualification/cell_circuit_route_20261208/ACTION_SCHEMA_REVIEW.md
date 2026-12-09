# Bind semantic action order to the native output schema

The original numerical port checked action-label uniqueness and output width,
but its native `output_schema` did not commit to the labels supplied to the
Python consumer. The same frozen profile could therefore accept either
`("A", "B", "C", "D")` or `("D", "C", "B", "A")`. An identical first-coordinate
maximum mapped to different semantic actions. The existing experiment passed
`ABCD`; this finding does not invalidate its recorded outcomes.

Newly generated port profiles use a canonical v2 JSON schema containing ordered
action labels, the native expert-routing rule and margin, and the separate
semantic child-action rule. `first_maximum` selects the first expert on a router
tie; the selected child's action still requires a unique maximum. Router native
uncertainty stops expert dispatch, while child native uncertainty suppresses the
semantic action. These are different decisions and are named separately in the
contract. The existing native
profile loader hashes the `output_schema` bytes and includes that digest in the
route-policy identity. The Python consumer now requires the exact same contract
before dispatch, and refuses changes to its frozen profile or action tuple.
Reordered labels or a changed routing rule/margin require a new schema and
therefore a different policy identity. The existing native policy independently
commits to its margin as well as the output-schema digest.

The semantic router builder and shared two-action fixture both emit this
contract. The identity and port qualifiers inherit the same fixture. The data
exporter emits features and heads, while the native profile and graph loaders
hash and propagate the supplied schema without substituting a legacy value.
The separate greedy native fixture updates its schema when changing its rule.
The native loader also validates structured v2 action contracts against the
actual routing rule, margin, child widths and both declared uncertainty rules;
unknown fields, malformed labels and contradictory contracts reject before
Circuit creation. Opaque legacy names remain usable only through historical
direct numerical replay. The semantic Python port requires the new contract.
Old profile artifacts remain unchanged and are deliberately refused
by the new semantic port; reproducing historical records uses their original
source, while new qualification creates new profiles and digests.

Seven focused Python tests pass: same-profile reordering is rejected; an explicitly
changed mapping has a different schema/profile identity; mutation after freezing
is rejected before dispatch; an ambiguous legacy schema is rejected; and profiles
from both actual generators (including both router rules) accept their declared
order and reject a reversal; native-rule/schema disagreement is rejected; and
the Python reference distinguishes router ties, child ties and both uncertainty
gates. These are adapter contract tests,
with zero native child processes, training runs or external effects. The updated
full native port qualification has not been executed in this change. Its new
cases require an actual greedy native router tie to select the first expert,
an actual tied child to abstain, and native router uncertainty to stop dispatch.
It also requires an explicitly reordered action contract, with identical head,
features and request identity, to change actual native policy and decision
digests while keeping logits unchanged and changing the semantic action. The
identity qualifier adds ten direct native rejection cases for the new contract.
That full native run remains required before closing the execution-path gate.

This binds the interpretation agreed by the numerical producer and consumer. It
does not prove that a teacher's label is correct, grant effect authority, or
replace the separate signed original-owner action metadata used in production.
