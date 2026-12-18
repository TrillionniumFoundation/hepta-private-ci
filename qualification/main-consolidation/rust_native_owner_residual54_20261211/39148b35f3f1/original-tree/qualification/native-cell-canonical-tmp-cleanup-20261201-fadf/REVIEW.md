# Independent review and verification scope

The change is based on exact wrapper source 7f5aa0980be069c3e40881f2acc52d80ad6c4622.
The original Rust subject, source 343cbf11238db2a320bbbe7f34df92bd3614bf98, is unchanged.

An independent read-only review by the chain_audit agent inspected the corrected
short_tmp.py without executing tests. It found no newly introduced permission
change through external symlink or regular-hardlink targets: os.fwalk yields
directory descriptors used immediately for fstat/fchmod with follow_symlinks=False;
only owner directory write/search bits are added, the original root identity gate
remains, and traversal/ownership/filesystem errors are retained.

The review explicitly identified an existing boundary: the final inspect_root
followed by path-based rmtree still has a same-UID concurrent rename window.
This bounded private CI cleanup repair does not claim isolation from an
adversarial same-UID process and does not broaden into a production janitor.

Local real-filesystem controls, as UID 1000 on Linux/Python 3.12.14, reproduced
the original PermissionError (seven passes, one error) and then passed all
eight methods with the corrected implementation. The three new cases check
the original read-only release scope, external target inode/mode/content,
and preserved unreadable-directory errors. Existing five controls are unchanged.

The original Actions wrapper used bash -e for unittest piped to tee. An actual
child exiting 17 was masked to exit 0 under that old pipeline, while the explicit
Bash pipefail form returned 17. The workflow adds explicit Bash only for that
control step and admits the independent fix branch. The complete original
two-platform Rust qualification remains required for the new wrapper commit.

Both earlier original Actions jobs remain failures due to cleanup, despite
their verified 815/814 native passes and unchanged post-tool Rust source.
Their complete original ZIPs and decoded job logs are retained alongside this
report. No new Rust job, model execution, final input access or final evaluation
was performed during this repair.
