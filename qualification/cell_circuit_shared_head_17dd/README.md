# Shared action heads in the durable Circuit owner

## Source composition checkpoint

This branch starts from the published shared-Encoder batch source/evidence head
`64b790b87e799adfa184652a9a32020ff10b4a1d`. The Circuit runtime and Automation
computation owner come from
`6fac77b3e43ce8f285e882c0defb8c5e3c1acbd2`, using the common base
`976a066054d7ced46319d8a3d60373b250a46859`.

The Agentd and Automation changes apply without conflict: the batch branch had
no changes in those crates. All imported source and test files match the
6fac source bytes; `source_composition.json` records their SHA-256 and Git blob
identities. No Cargo dependency changes are needed. Automation's existing Bazel
migration glob includes migration 0023.

Neuron keeps the complete latest batch, ActionOnly learner/statistics/certificate,
input preflight and live dispatch-fence implementation. The older single-head
implementation and exports in 6fac do not overwrite those files. Its one required
`CellWitnessedCheckpointV1::activation_q24` accessor is added; that file then
matches 6fac exactly. The accessor exposes data, not a private batch or owner
capability.

The terminal readback, original-claim admission, reconciliation and clock guards
from 6fac are included. This composition does not add a shared computation yet.
The existing numerical batch is a real single-Encoder call, but its last-key
cache is not durable history or global deduplication.

## Qualification boundary

The original 324-test Neuron and 132-test Automation results describe their
respective original source snapshots. They are not results for this combined
tree. Native qualification of the final combined source is **PENDING**. No
native test, compile, formatter or lint execution is claimed at this checkpoint.

The next source stages must atomically reserve the complete ordered member set,
preserve each member's real claim/fence, retain one shared response/cost, and
allow only the newly committed private group ticket to enter the numerical
owner. Recorded unknown is not a resolved response; it must not complete a
Circuit or release a live physical owner.

The scope is one actual Automation owner database. Disk rollback/fork, copied
databases, source enrollment, teacher authorization and useful-work rewards are
not established by this source composition or its content hashes.
