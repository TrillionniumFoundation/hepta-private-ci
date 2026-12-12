# Separate dev Memory owner RPC: native qualification

Frozen product: `334edfbecaeb394de846bf1a535a85ba4c63f0d4` (#7871).
This includes the concrete owner service, four state controls, the real operator
subprocess fixture, and two explicitly ignored cross-UID fixture entrypoints.
The independent rollback-fixture diagnostic from `22b55227b758b90ba0078afc915f9fc7272ba5cd`
remains in the complete package. No production Memory integration is included.

## Preserved preflight failures

Run 46685634637 stopped before compilation because DotSlash was absent. Run
46688687469 installed the pinned launcher and then stopped at the real Buildifier
check of BUILD attribute order. Neither epoch ran package or cross-UID tests.
The new source moves one attribute to canonical order; its argument values and
all native assertions remain unchanged. Standalone tool download timed out, so
no local Buildifier success is claimed. The original hosted format preflight is
still mandatory before compilation.

## Original dependency preparation

The original generator and check ran once at `d7d93a4ea8d5cb405f215856e139cf11f1d1483e`,
run 46677692318/job 142750022470. Original artifact 15505085622 is 802837 bytes,
SHA-256 `c2a8deff446d5a8d96c624bd92c0d8a80c67e5423a9c7f2e45b92819cd4be4ef`.
Independent readback checked all 273 manifest files and 247 raw selected Git
sources. The generated module lock is byte-identical to input blob
`14aa1e84d3f064cbfbec69b528b725740fe21b8c`. This product changes only the physical
fixture and its compile-data declaration after those exact dependency inputs.

## One frozen execution per platform

Ubuntu, macOS ARM, and the additional macOS Intel target have independent jobs.
Intel provides its own evidence; it does not replace or qualify a cancelled ARM
job. No automatic job retry, test retry, filter of the original package, or
increase to original test deadlines is configured.

Original format preflight precedes building the four actual production binaries.
Actual Cargo and nextest metadata bind every Agentd non-test binary and the new
physical test executable. The final freeze follows complete inventory building.
Initial identities and all later phase identities are retained separately.

The complete original Agentd package must pass every active inventory case once,
with zero retries and two threads. Its six original ignored identities remain
exact; the two new privileged identities remain separately ignored in this run.
Nine required cases include all three original owner CLI controls, four state
controls, the operator RPC control, and the original rollback rejection case.

The driver then invokes exactly `dev_owner_rpc_cross_uid_state_and_revocation`
once from the actual frozen test executable. That parent runs four same-executable
children using real UID changes: wrong UID, Bootstrap/Ack, Remember Pending, and
post-revocation refusal. The source tests verify private files are inaccessible
and both server and client peer identities. No account or host checkout permission
is changed. The direct parent must report exactly one pass; ignored is not pass.

Scoped fix and final format follow all tests. There are no tests after these
steps. All five executable identities, source cleanliness and private temporary
cleanup must remain intact. Failures retain intents, original logs, JUnit,
inventory, source bytes/diff, measurements and manifests.

## Scope and publication status

Native execution for this epoch is pending at publication. This is the separate
operator-configured dev owner protocol, not a Memory mutation, natural-user
consent, teacher correctness, online training, adoption or reward qualification.
Ack is the authenticated client's report, not independent SQLite proof. Unknown
mutating replies never authorize an automatic retry. The private root lock does
not prevent operator cloning or rollback of the entire root. Network waits are
bounded; synchronous fsync is not preempted by that timer.

Canonical short temporary roots are explicit fixtures, not a claim about default
long-path production behavior. Sources are a selected scope; executable bytes
are not archived. CPU covers waited child processes and wall covers the wrapper;
checkout, tool setup and total host/GPU/teacher costs are not measured.
