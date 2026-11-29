# Exact seven-workflow Prettier repair

The first formatting commit is 2984fa09401c21e3987ea30a77266da45a02283b in draft #7323. Its real hosted repo-checks job 141206570471 passed the original `just fmt` check, then failed the next original Prettier check on these seven workflows. This continuation applies the existing lockfile's Prettier 3.5.3 to exactly those inputs.

The only workflow changes are quote spelling and wrapping of existing flow sequences. Full YAML node tags, scalar values, mapping order and sequence contents are equal for all seven files. Triggers, branch/path filters, permissions, action revisions, commands, environment values and timeouts retain their original values.

The native isolated projection contains 17 exact source files. Original Prettier check fails before the change and passes after; formatting took 0.102845 seconds. The final original scoped `just fmt` command passes and performs no YAML work, so the explicit Prettier check establishes this local format result. No semantic tests were executed for this mechanical change and none ran after final formatting. The full hosted check at the new commit remains a separate result.

`complete-evidence.zip` retains all 77 original native files, complete decoded original repo-checks and SDK job logs, the independently read Git trees, source pins, full patch, formatter stdout/stderr, runtime pins and full YAML semantic comparison. The outer manifest hashes every member. The SDK log records its actual 46/47 result; it is not replaced by the separate Cargo SDK passes from another source. Other cargo-deny, SDK and Bazel failures are not claimed fixed by formatting.
