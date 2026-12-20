# Dependency lock consistency

The Cargo lock advances the three Serde components from the yanked 1.0.229 to
1.0.230. The repository Bazel dependency resolver regenerated `MODULE.bazel.lock`;
`just bazel-lock-check` returned 0 on that result. The local Java trust store
needed the environment's configured CA. TLS checks remained enabled and repository
trust settings were unchanged. Earlier failed invocation logs remain alongside
the successful update and check.

`result.json` binds the input files and exact compressed logs. This is an actual
local repository lock check, not a claim that every remote CI job passed. Cargo
policy and Rust execution results are recorded separately.
