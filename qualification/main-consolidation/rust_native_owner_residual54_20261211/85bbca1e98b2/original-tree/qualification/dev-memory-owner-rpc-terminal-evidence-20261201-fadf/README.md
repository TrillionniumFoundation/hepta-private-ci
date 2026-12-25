# B owner native qualification: all three platform outcomes

The fixed source is `b1785f328b5a99da77b50b1e8ffd09023b7959e2`, with product
`334edfbecaeb394de846bf1a535a85ba4c63f0d4`, from run **46694673041**.

| Platform       | Job          | Original complete package       | Explicit cross-UID parent                | Qualification            |
| -------------- | ------------ | ------------------------------- | ---------------------------------------- | ------------------------ |
| Ubuntu 24.04   | 142811263170 | 282 passed, 0 failed, 8 ignored | 1 passed; four checked child invocations | Passed                   |
| macOS 15 Intel | 142811264027 | 275 passed, 7 failed, 8 ignored | Not reached                              | Failed                   |
| macOS 15 ARM   | 142811263945 | No runner and no steps          | Not executed                             | Cancelled; cause unknown |

The complete package retained six original ignored identities and two explicit
privileged identities. Those eight defaults are not counted as passed tests.
Ubuntu then ran the frozen privileged parent once, followed by the original
scoped fix, final format and source checks. All nine commands returned zero. All
five executable identities were stable after the complete inventory build and
through native tests, the explicit parent, fix and format. Three Agentd
executables changed between the initial build and that freeze; those initial
identities are preserved. Executable payload bytes were not archived.

The Intel command returned 100 after its complete package. Six failure records
explicitly report the endpoint owner/group/02710 check. The other fails the
initialization-success assertion in the same fixture. Cross-UID execution, fix
and final format were not reached. The original rollback diagnostic passed on
both executed platforms: 0.265 seconds on Ubuntu and 0.706 seconds on Intel.
Neither result erases any earlier platform failure.

## Original bytes and scope

The Ubuntu ZIP has 212 members and a complete 210-file inner manifest. The Intel
ZIP has 194 members and a complete 192-file inner manifest. Every manifest file
and every one of the 159 selected raw Git source files in each archive was
independently verified against the exact, nontruncated 12,732-entry source tree.
The complete job logs, original jobs metadata, command logs, JUnit, failure
records, binary snapshots and cleanup records remain available.

Two of the 30 source pins were not included in the original selected-source
copy: the formatter configuration and the Cargo binary helper. Their actual
original Git bytes were retrieved from the same source tree and are preserved
separately in `SOURCE_RECOVERY.json.gz`. The Ubuntu reader checks all 30 pins
using the 159 retained files and those two recovered files. No ZIP was changed.
The first reader's failed assumption and its original error are retained in
`READER_HISTORY.json.gz`; a later scope-wording correction changed no numeric
or identity result. This is selected source custody, not a complete dependency
closure or a retained executable distribution.

## Reproduce without executing the archive

Use a new output directory. The preparation step verifies both original ZIP
identities and all thirteen input gzip containers before writing their
original bytes. The two readers then examine the saved artifacts without a
network request, import of archive code, native test, model call or sudo:

```bash
python3 prepare_inputs.py --root . --output /tmp/owner-b-inputs-new
python3 verify_ubuntu.py --archive ubuntu/ORIGINAL.zip --git-source /tmp/owner-b-inputs-new/SOURCE_GIT_INPUT.json --recovered-source /tmp/owner-b-inputs-new/SOURCE_RECOVERY.json --output /tmp/owner-b-ubuntu-new.json
python3 verify_intel.py --archive intel/ORIGINAL.zip --git-source /tmp/owner-b-inputs-new/SOURCE_GIT_INPUT.json --output /tmp/owner-b-intel-new
```

Every output must be new. The original Intel network reader and its expired-URL
403 are retained in the history. The signed URL had expired before that request;
a fresh official URL for the same artifact was then used once. The saved Intel
reader reproduced the exact original readback bytes without another download.
A successful reader result verifies the recorded outcome; it does not convert
Intel's failed qualification into success.

The complete saved bundle was exercised once to completion: preparation and both
portable readers returned zero and reproduced the exact original readback bytes.
`BUNDLE_READBACK.json.gz` records those three commands. `BUNDLE_PROCESS.json.gz`
retains both the successful process and the first packaging failure: on the
case-insensitive filesystem, a command receipt named `ubuntu.json` collided with
`UBUNTU.json` after the Ubuntu reader had passed. Only the command receipt names
were changed to `COMMAND_<name>.json`; the readers and original ZIPs were unchanged.
These two supplemental containers are execution records, separate from the
thirteen input containers consumed by `prepare_inputs.py`.

## Narrow fixture follow-up

A separate, nonprivileged macOS diagnostic used only a new owned directory. Its
inherited group was 0. The original chmod call returned success but actual mode
was 0710; setting the owned directory to the current effective group before
chmod produced 02710 on the same inode. The temporary directory was cleaned.
This reproduced a platform mechanism; the original Intel job did not preserve
that directory's mode metadata.

The subsequent source `9c90fd56b58995a96be8ba1594b7a7cbd975178c` changes only three
test fixtures: set the owned endpoint group before chmod, assert actual UID,
GID and mode, and use the endpoint group in the RPC configuration. Production
checks and original assertions are unchanged. It was integrated normally into
D product `5cb7302ff404aa8df0421d9109ffd6f11b8b4f64`. Standalone formatting passed;
At that fixture source’s preparation freeze, native repair tests were NOT_RUN; subsequent qualification epochs are tracked separately.

B proves the separate development owner protocol on the executed Linux scope.
It does not prove Memory writes, live Worker integration, training permission,
teacher correctness or useful-work settlement. The recorded child CPU excludes
checkout, tool setup and other host work and is not a complete cost receipt.

## Evidence-only formatting

`PROJECT_FORMAT.json.gz` records the exact original project formatter entry points
and locked Prettier check on this evidence candidate. The project formatter's
selected language groups do not include qualification Python, Markdown, JSON,
ZIP or gzip files, or the text allowlist; that scope is recorded explicitly.
A successful scoped entry point is not a full repository formatting gate.
No native test or archived program is run while preparing this evidence stage.
