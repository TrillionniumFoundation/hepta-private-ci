# Keyring 995 four-node source retention

This directory indexes the four original commits from 995b68e2759f550c54ad70be4ea65236c61ab6a6 through 4db6ca551a6464bcffd12936404d13c4cc471225. Their real predecessor is 2d586a74991ff0163b4e5368455f93406ae1ccad, whose separate nine-node Bazel review is a prerequisite.

The current source already retains the synchronous Keyring 4 / Core 1 migration, both crate manifests, OAuth production behavior and all original Rust controls. It also retains the current owned initialization error and current backend documentation. The current resolved dependency graph is kept intact; the older lock snapshot is not installed.

The source adaptation preserves the existing successful-response requirement in the UI test and adds a scheduled 5000 ms completion bound. It does not accept a failed CDP loading event as successful response completion. The two additional Bazel integration binary declarations preserve original configuration; neither current package has a tests/*.rs integration root. Their current source unit tests use the separately reviewed unit-test binary configuration.

keyring-sync-lock-proposal.yml.source retains the final original workflow with two previously reviewed toolchain updates: the dtolnay/rust-toolchain action revision changes from e081816240890017053eacbb1bdf337761dc5582 to d86e0fa8f147d6539442c26a61ebba8becc19489, and the explicit Rust version changes from 1.95.0 to 1.96.0. All other workflow bytes match the final original source. It is historical material, not an active Actions workflow. The original workflow runs network dependency resolution, optional advisory diagnostics and artifact upload. It has not been executed here. All earlier versions remain indexed by original commit, path, mode and blob in SOURCE_RETENTION.json.

No historical test, credential backend, UI scenario, failure control, model, Cargo resolver or Bazel process was executed by this source review. Commit messages and old workflow steps do not establish current runtime qualification.
