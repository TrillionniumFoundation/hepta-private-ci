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
