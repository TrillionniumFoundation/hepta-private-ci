# Exact original-source comparison under a private canonical temporary root

Original source **343cbf11238db2a320bbbe7f34df92bd3614bf98** passed the complete
five selected packages on Linux (814 passed, six skipped), while the original
macOS 15 ARM run failed (777 passed, 37 failed, one timeout, six skipped).
PR #7770 retains the complete original logs and failures.

Of the 38 ARM failure blocks, 22 explicitly report a Unix socket path exceeding
SUN_LEN, ten report noncanonical cognitive roots, two reject an AuthBus
checkpoint parent and two reject a recovery frontier path. The remaining
wiremock zero-request failure and the 60.009-second supervisord timeout have no
established underlying cause. A shorter root is a controlled comparison, not
an assumption that all failures are fixed.

This workflow checks out **the unchanged original 343 subject** separately from
the explicitly pinned qualification wrapper. The wrapper verifies both heads
and a clean subject, creates a fresh exclusive directory under canonical /tmp
(/private/tmp on macOS), then requires its actual owner to equal the executing
user, exact mode 0700, no symlink, and a path of at most 32 bytes. It records
parent, device, inode, UID, mode and actual byte length. All original test and
CLI child processes inherit the same TMPDIR, TMP and TEMP values.

The original runner executes in the same Python process. Its exact five-package
selection, two threads, zero retries, all assertions, symlink/canonical-path
security checks, 60-second nextest deadline, process-group termination and
finally evidence preservation remain unchanged. Original tests are followed by
the original scoped fix and explicit-base fmt; no tests are run afterward.
The wrapper neither rewrites production paths nor relaxes SUN_LEN.

Before cleanup, surviving temporary .log files are retained with a per-file
1 MiB tail limit and aggregate 16 MiB byte limit. The manifest states partial or
changed reads explicitly. This can preserve a killed supervisord child's log
without claiming it replaces the complete original test log. Cleanup only
removes the directory allocated by this wrapper after rechecking its exact
identity and permissions. A changed root is retained and reported, not deleted.
Cleanup failure cannot replace an earlier original test exception.

Five real Python controls exercise child inheritance, symlink root/parent
rejection, an actual foreign-owned /usr directory, mode and inode replacement
rejection, and an overlong root rejected before any child executes. The first
local control run was 4/5: it incorrectly assumed / was foreign-owned in the
sandbox, where / has the same UID as the user. The control was corrected to
the actual foreign-owned /usr directory, without changing production checks;
the corrected run passed 5/5 in 0.022 seconds. This is wrapper qualification,
not a new Rust package pass. Both platforms must run their own controls and
original Rust packages in the new workflow before any success is claimed.

Default macOS temporary-root compatibility remains a separate product/fixture
issue. This comparison establishes an explicit valid execution prerequisite;
it does not claim every arbitrary long or symlinked production root works.

## Actual canonical-root results and bounded cleanup correction

The original wrapper `7f5aa0980be069c3e40881f2acc52d80ad6c4622` completed
Actions run **46568550714** with two failed jobs. The exact unchanged Rust
subject remained **343cbf11238db2a320bbbe7f34df92bd3614bf98**:

| Platform and original job | Actual native tests | Native test body | Build plus tests | Final job |
| --- | --- | ---: | ---: | --- |
| macOS 15 ARM, 142373594280 | 815 passed, 6 skipped | 62.945 s | 575.343885542 s | Failed during cleanup |
| Ubuntu 24.04, 142373594640 | 814 passed, 6 skipped | 88.364 s | 631.153504785 s | Failed during cleanup |

Both original runs also completed scoped fix, format and diff check with exit
zero. Their original manifests have all 14 entries verified; TOOLING_SOURCE
reports unchanged source, no changed paths, and no tests after tooling.
The outer TEMP_RESULT records cleaned=false, root_exists=true and the original
PermissionError. Cleanup reached read-only release fixture directories and
could not unlink their entries. The Rust passes do not make these failed jobs
successful, and these times do not compare training or inference performance.

The correction retains the original exact root/UID/device/inode/mode gate.
After the original test scope has ended, it opens the root without following
a symlink, verifies the descriptor identity, and walks directory descriptors
without following descendant symlinks. It adds owner write/search permissions
only to same-owner, same-filesystem directories. Regular files are never
chmodded; an external hard link therefore cannot change an external inode's
permissions. Traversal errors, unreadable directories, changed roots and
cleanup errors still propagate. Product release files remain read-only during
the tests. The existing descriptor-safe rmtree performs deletion after another
root identity check.

This remains a private CI temporary-root owner. The original final path-check
to rmtree race against a malicious same-UID rename is not removed by this
narrow change; no same-UID adversary isolation is claimed.

The original five controls remain. Three new real-filesystem controls cover
read-only release cleanup, unchanged external symlink/hardlink targets, and
preserved unreadable-directory errors. On unprivileged Linux/Python 3.12.14,
the original implementation plus these controls ran eight methods: seven
passed and the read-only release cleanup raised the original PermissionError.
The correction passed all eight methods, with zero skips, in 0.030 seconds.
This is a local wrapper result; the new wrapper still requires its own complete
Ubuntu/macOS Actions gate.

The same workflow admits the independent
`fix/native-cell-owned-tmp-cleanup-20261201-fadf` branch and uses an explicit
Bash shell for the control pipeline, so pipefail preserves a failing unittest
status through tee. The original workflow logs used bash -e without pipefail.
No Rust source, selected package, assertion, test deadline or retry policy
changes. Complete original ZIPs, decoded workflow logs and local failure/pass
receipts are retained in
`qualification/native-cell-canonical-tmp-cleanup-20261201-fadf/`.
