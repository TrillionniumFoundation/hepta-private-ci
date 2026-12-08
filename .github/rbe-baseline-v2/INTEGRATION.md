# RBE source integration and qualification boundaries

This directory preserves the complete new-baseline source from
`59dba827c6cd0a1125d82d66c3556a528c44aba1`, together with reviewed integration fixes.
The complete 27-path disposition is recorded in
`qualification/rust_consolidation_20261207/rbe_59dba/WHOLE_TIP_DISPOSITION.json`.
The original commit remains an additional parent of the integration history.

## Running after branch consolidation

The workflow supports manual dispatch on `main`. The supplied `source_sha` must
equal the dispatched commit, and the checked-out commit, tree, workflow and
source files are independently checked. A push to `main` does not activate the
workflow. The previous dedicated integration-branch push path is retained for
its original source history and remains confined to that exact branch.

`publish_private` defaults to false. A manual request must explicitly select it
before publication and the separate reader run. Existing private-package
identity checks, distinct credentials, same-architecture needs chains and
exact artifact identities remain in force. Each role retains its original
21-minute job limit. The build creates one absolute 1200-second image deadline;
publication, reader execution and queue delay consume that same deadline.

## Integration fixes

Every Git-capable subprocess wrapper sets `GIT_NO_LAZY_FETCH=1` after environment
overrides are applied. This setting is passed to child processes without adding
a global Docker image environment variable.

Coordination admits a queued downstream job only when its runner ID is the
integer zero, runner name is empty and steps is an empty list. Missing or null
metadata does not establish an unallocated job. An active role requires a
positive integer runner ID, a nonempty runner name and a steps list. Jobs still
omitted by GitHub because their needs have not completed remain an explicitly
supported case; omission does not reserve a runner or reset the image deadline.

The original 92 helper tests and 10 additional regressions all passed in native
job `ai395/1a252ef04fb-e37d-19b01`. Source bytes stayed unchanged during those
tests. Ruff 0.15.13 ran last; all ten formatted Python ASTs remained equal and
no tests ran after formatting. The earlier job
`ai395/1a252ed4aad-e37d-19af4` retained its actual 101/102 result: one new test
incorrectly compared a CompletedProcess object with bytes. The corrected test
checks its return code and stdout; production code did not change between
those two attempts.

## Image and whole-workspace evidence

The already verified ARM image is
`ghcr.io/trillionniumfoundation/hepta-rbe-openssh@sha256:3cf2beccba6cc80b1a78bd027736ee58b93e0a793d0385b68a32e38a4185ca7f`.
Its actual build, private publication and independent-reader evidence belongs
to source `59dba827c6cd0a1125d82d66c3556a528c44aba1` and run `47935193524`.
It is not an image built from the later integration fixes. The consumer pins
retain that exact source and image identity.

The helper test result does not qualify a new image, the eight actual OCI
tamper cases against a newly built image, AMD64 image execution, the original
RBE Rust suite, or the whole current workspace. Those gates retain their own
actual results. The original `rbe-openssh/PLAN.md` and `plan.json` are preserved
historical preparation records; their source-only statements describe that
earlier phase rather than superseding the separately retained ARM evidence.
