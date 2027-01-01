# Sealed package and runtime owner

This directory's scientific protocol is independent of its host. None of the
preparation scripts compiles or runs a model while being prepared. Root owns
the final source freeze, generic binary build, publication, runtime request,
execution and collection. The template plan is deliberately not executable.

## Build once and bind the package

Compile the native entry comparison.rs using the declared Rust compiler,
edition and ordinary -O. Do not use target-cpu=native. Record the compiler
version/hash, command, binary SHA/size, exact source hashes and actual required
ELF GLIBC symbol versions. The observed Colab is x86_64 with glibc2.39; a build
on a newer glibc host needs an explicit ABI compatibility check.

The build owner records a compiler attempt before launching it in its own
process group. Success, launch failure, timeout and interruption retain elapsed
wall time, the measured RUSAGE_CHILDREN CPU delta and an actual exit code or
explicit unknown status. Timeout cleanup addresses only that owned process
group, including a linker child. The measured child CPU is not a claim to have
recovered unreported descendant work.

PACKAGING_RECEIPT.json is an external receipt for manifest/archive creation,
including failures and its own elapsed time. It is not an archive member and
never rewrites the already sealed BUILD_RECEIPT.json. PACKAGE_IDENTITY.json is
also outside the package. Compilation, packaging and their enclosing builder
intervals must not be added as if they were disjoint.

CLOUD_INPUTS.zip contains the generic binary, complete required native source,
run_comparison.py, EXECUTION_PROTOCOL.json, supporting source/provenance, and
a root member named INPUT_MANIFEST.json. It contains no input dataset copy and
no embedded final RUN_PLAN.json. Use file members only, no directory entries,
links or repeated names. The manifest has this shape:

    {
      "schema": "hepta.hcsn.reflected-comparison.package.v1",
      "source_commit": "full source commit or separately explained freeze",
      "binary_path": "comparison",
      "owner_path": "tools/hcsn/reflected_comparison_20261221/run_comparison.py",
      "protocol_path": "tools/hcsn/reflected_comparison_20261221/EXECUTION_PROTOCOL.json",
      "build_receipt": {"path": "BUILD_RECEIPT.json"},
      "files": [{"path": "comparison", "bytes": 123, "sha256": "..."}]
    }

The files array must enumerate every ZIP member except INPUT_MANIFEST.json
itself. Each path is canonical and relative, with exact byte length and SHA256.
The build receipt and all dependencies belong in that array. The example
length/hash above are placeholders, not real executable identities.

Publish that archive, then fill a separate RUN_PLAN.json from
[RUN_PLAN.template.json](RUN_PLAN.template.json): source-bundle full-commit URL,
size/SHA, actual manifest SHA, protocol SHA and unique runtime request identity.
Set status to sealed_for_one_execution only after all identities are concrete.
This order avoids archive or manifest self-reference.

## Bootstrap and owner

[cloud_bootstrap.py](cloud_bootstrap.py) accepts a plan filename, or an embedded
JSON string named _EMBEDDED_RUN_PLAN_JSON prepended to its source for the cloud
task's inline-code limit. It downloads the two pinned public GitHub archives,
checks their size/hash and every package member, and extracts only the declared
fit, development and initializer members from the parent archive. It reads no
credentials/account configuration and installs no compiler or dependency.

After setting one CPU affinity and explicit resource limits, bootstrap execv
enters [run_comparison.py](run_comparison.py), preserving the cloud PID and the
original monotonic deadline. The reviewed hepta-runtime runner executes user
code in its own child, so this execv does not replace the parent responsible
for final status and artifact collection. Native stages inherit that child's
process group; they do not start detached sessions. The owner takes explicit package-root, manifest,
binary, inputs, new working-dir, run-plan and archive arguments. It verifies
all inputs before launching the five native stages in the scientific protocol.
The same binary and same preflight evidence are rebound before later stages.

The resource envelope is 600 seconds for the outer task, with45 seconds reserved
for collection artifacts, single CPU affinity and at most2GiB RLIMIT_AS.
AS, CPU, FSIZE and NOFILE caps each take the minimum of the requested maximum
and a finite inherited hard limit. The scripts never raise an inherited hard
limit and retain requested, before, applied and after values. A lower inherited
limit is not permission to allocate more resources; it may make a job fail.
In particular, the reviewed runner's default32MiB file hard limit remains32MiB,
even though the preparation code's local per-file maximum is64MiB. RLIMIT_AS is
a per-process virtual-address-space bound inherited by children, not a cgroup
total-memory bound. Actual host CPU model, affinity and rlimits are recorded.
No child compiler or external subprocess is permitted in the native driver.
The exact public runner evidence and limits of the installed-source observation
are recorded in [HOST_CONTRACT_REVIEW.md](HOST_CONTRACT_REVIEW.md).

## Evidence and failures

Each stage has a started owner receipt before launch. Raw stdout/stderr and
native WORK/SUMMARY files are preserved even on failure. Complete status
requires native exit0, matching stage, complete/passed true, matching work
snapshots and explicit null in_flight. A failed or interrupted stage's last
known work is only a prefix; unknown suffixes are not replaced with zeros.
Later stages stop, and science is never retried automatically.

The result ZIP includes all scientific outputs, every rejected candidate record,
frozen source/provenance and the exact three model input files actually used.
Input and package hashes are rechecked after execution, including failures.
The ZIP omits only the reconstructable executable, which remains identified by
the public frozen source package. Raw models/gradients/checkpoints are kept.

RESULT_IDENTITY.json records the ZIP hash, size, scientific completion and
artifact completion separately. A ZIP limit or archive-write failure produces
an explicitly incomplete receipt archive. The complete raw output is then
only in the task-owned runtime; its persistence after runtime release is not
guaranteed. Collecting that receipt is not equivalent to collecting complete
scientific evidence. Root must inspect that status before releasing a runtime.

Bootstrap, native process, nested training/search and archive clocks have
different scopes. Keep them separate; do not add nested intervals twice.
The32MiB result cap and cloud route do not alter the scientific acceptance rule.
