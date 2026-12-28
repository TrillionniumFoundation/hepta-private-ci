# Actual Cargo path correction V1

The first V2 run, job 1a2be8a9227-49c7-cfab, remains failed. Its actual
supervisor no-deadline check passed. The owned Python wrapper exited 1.
Cargo Popen raised FileNotFoundError for /Users/qianqi/.cargo/bin/cargo
and returned no Cargo PID. No Rust typechecking result, test, binary invocation
or model prediction was obtained from that launch failure.

The previously successful integration compile's original TOOLCHAIN.json
(SHA256 5dcb8685f422a07056b7e528d42d0c39e66676cc730dd9a7770cd07e7bf48c8f)
and command.start.json were read, without invoking a compiler or version
command. The actual configured Cargo is /opt/homebrew/opt/rustup/bin/cargo,
resolving to the existing rustup-init proxy. The actual API rust-toolchain.toml
is 1.96.0, matching that original tool binding.

This amendment supersedes the literal Cargo path in V2; all other V2 clauses
remain. The successor changes the Cargo executable and PATH to observed paths.
It pins the actual proxy, selected 1.96.0 Cargo and rustc file bytes before
and after compilation, explicitly selects that rustc and existing rustup
home, and rejects any tool change. The Rust wrapper, API source, original
27-entry lock, leaf overlays, numerical functions and native operation schema
remain unchanged. There is still one offline Cargo build request, no tests
or binary invocation, natural wait4, and the actual H request no-deadline gate.

V3 uses a new source package, target/output directory and idempotency identity.
V2 raw stdout/stderr, command/PID/cost receipts, host originals and failed
BUILD/FINISH are retained. Its status is never edited. The successor needs
independent source/input review before execution; this is not an automatic
retry of the old request.
