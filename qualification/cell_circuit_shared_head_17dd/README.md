# Shared action heads in the durable Circuit owner

## Current result

The shared storage and real Agentd owner are implemented in separate source
stages. The sole bounded native attempt passed the complete Automation package:
**136 tests passed, 0 skipped**. It then reached its 600-second deadline while
compiling Agentd dependencies. **Agentd execution tests and final scoped
Clippy/format qualification remain OPEN.** This is a review checkpoint, not a
claim that the composed runtime is qualified.

The exact tested source snapshot is local commit
`c9c7f8ae21f6dccdec46f65c0deb8afb0858acb6`. It restores the original pretest
formatter output; no second test or formatter run was substituted. All 68
changed source files match the native inventory. The original receipt remains
`complete: false`; the timeout is preserved as a timeout.

See [QUALIFICATION.md](QUALIFICATION.md) for exact commands, source identities,
logs, export records and unresolved gates. [DESIGN.md](DESIGN.md) describes the
actual admission/result/adoption boundary and its limits.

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
from 6fac are included. That initial mechanical composition checkpoint did not
add a shared computation; the following source stages implement it.
The existing numerical batch is a real single-Encoder call, but its last-key
cache is not durable history or global deduplication.

## Qualification boundary

The original 324-test Neuron and 132-test Automation results describe their
respective original source snapshots. They are not results for this combined
tree. This branch's own Automation result is the 136-test run described above;
the Agentd and final lint gates remain incomplete.

The implementation atomically reserves the complete ordered member set,
preserves each member's real claim/fence, retains one shared response/cost, and
allows only the newly committed private group ticket to enter the numerical
owner. Recorded unknown is not a resolved response; it must not complete a
Circuit or release a live physical owner. The Agentd controls for these owner
behaviors are present in source and have not yet run successfully.

The scope is one actual Automation owner database. Disk rollback/fork, copied
databases, source enrollment, teacher authorization and useful-work rewards are
not established by this source composition or its content hashes.
