# A32 configured V8 closure classifier

This directory preserves the complete three-file change from source d4f5f05055a5094e090945d99900658d7b4370df (fix/a32-v8-build-label-classifier-20261022). The unchanged original formatter module is included because the native helper imports that sibling.

The classifier identifies actual V8 repositories, packages and rules while accepting UUID src/v8.rs and ARM crypto source filenames. Its four original tests cover these distinctions, missing owning targets and canonical closure sets.

The earlier helper is already preserved in the 7d321397fda8b06afda8f29d7ef71520995d5f12 diagnostic directory. The automatic rename merge would modify that immutable historical helper and reactivate a root workflow whose root sibling helper is absent. This separate source directory keeps all changed original blobs and modes without rewriting the earlier archive.

Run the original classifier contract suite from the repository root:

    python3 -B -m unittest discover -s qualification/rust-consolidation/historical-diagnostics/d4f5f05055a5094e090945d99900658d7b4370df/.github/scripts -p 'test_a32_exec_native_closure.py' -v

All four tests passed against these exact bytes. They exercise pure configured-label parsing. The pinned historical Rust 1.95/macOS native collector was not run, and no native execution capability is claimed. The preserved workflow is nested under qualification and does not register an active GitHub workflow. All original collector source-manifest, branch, toolchain and host guards remain unchanged.
