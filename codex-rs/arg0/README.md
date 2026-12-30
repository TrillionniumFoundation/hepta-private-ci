# codex-arg0

This crate bootstraps helper dispatch, invocation-scoped executable aliases,
environment setup, and the async entry point. [src/lib.rs](src/lib.rs) owns the
dispatch and guard lifetime.

## Helper and ordinary startup

`dispatch_helper_mode` dispatches the existing apply-patch, Linux sandbox,
Unix exec wrapper, exec-server, filesystem, and Windows sandbox helpers where
supported. `dispatch_helper_if_requested` and
`dispatch_hidden_helper_if_requested` are compatible public entry points for
the same dispatcher. Recognized helpers exit through their own entry points.
Ordinary invocations return before dotenv loading, PATH alias preparation, or
runtime threads, so an embedding can bind its private home before ordinary
startup. Helper behavior and OS enforcement belong to the dispatched crates.

`arg0_dispatch` performs ordinary initialization during single-threaded startup:

1. Load the configured Codex home's `.env`. The filter excludes `CODEX_`
   keys and the installed host configuration keys
   `HEPTA_SELF_ITERATION_HOST_CONFIG`,
   `HEPTA_SELF_ITERATION_HOST_CONFIG_DIGEST`, and
   `HEPTA_MODEL_CREDENTIAL_PROFILE_HOME`, with case-insensitive matching.
   Missing or unreadable files and individual parse errors are skipped.
2. Prepend the install context's optional package PATH directory, then prepare
   aliases beneath the Codex home's `tmp/arg0` root. Unix uses executable
   symlinks; Windows uses the apply-patch batch route. The Unix temporary root
   uses mode 0700. Release builds reject a Codex home beneath the system
   temporary directory.
3. Retain the `TempDir` and locked `.lock` file in `Arg0PathEntryGuard`.
   Cleanup skips directories without a lock or with a held lock. Alias setup
   failure reports a warning and retains the package PATH when available.

`arg0_dispatch_for_executable(&Path)` prepares aliases for an explicitly
selected executable. This supports a test harness whose own executable cannot
perform early helper dispatch. Call it before creating other threads.

`arg0_dispatch_or_else` retains the guard through the complete async
`main_fn`. It starts the `codex-main` thread and Tokio workers with a 16 MiB
stack budget. Runtime or thread creation errors propagate, and a joined panic
is resumed. The aliases remain present until the main future completes.

`arg0_dispatch_or_else_with_preflight` accepts a synchronous closure returning
the async entry function. The preflight runs after helper dispatch and before
dotenv, aliases, threads, or the main future. To adapt an earlier two-argument
caller, return its main function from the preflight closure:

```rust
arg0_dispatch_or_else_with_preflight(|| {
    check_owner()?;
    Ok(main_fn)
})?;
```

The caller must enter during single-threaded startup and keep the preflight
free of spawned threads or async runtimes. An embedding verifies its own
inherited ownership and capabilities before making any privilege transition.

`Arg0DispatchPaths` carries stable self, Linux sandbox, and Unix exec-wrapper
paths. Linux prefers the sandbox alias, then the current executable fallback.
Keep the guard alive while using these paths. In tests, `current_exe()` may
name the test harness; the product executable must be supplied or built by the
caller.

## Development and validation

From the repository root:

```sh
just test --locked -p codex-arg0
```

[src/tests.rs](src/tests.rs) contains the packaging PATH, alias lifetime,
janitor, filesystem-helper child, and protected-dotenv regressions.
[src/preflight_tests.rs](src/preflight_tests.rs) exercises the registered
[test_arg0_preflight](src/bin/test_arg0_preflight.rs) binary on Linux, including
refused startup, accepted startup, and helper priority. Keep the child process
deadlines and error assertions when changing these fixtures. Platform-specific
behavior also requires validation on its target platform.
