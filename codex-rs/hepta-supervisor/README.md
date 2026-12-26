# Isolated operator agent launcher

`hepta-agent-launch` owns the ordinary lifecycle of one agent in a new local task root. It uses `FleetRegistry::initialize`, `register`, and `Supervisor::start`; the operator never constructs registry or lifecycle JSON. The existing `hepta-supervisord` and user services retain their existing behavior.

```text
hepta-agent-launch \
  --task-root ABSOLUTE_NEW_DIRECTORY \
  --agent-id CANONICAL_UUID \
  --agentd-bin ABSOLUTE_EXECUTABLE \
  --borrowed-provider-auth-store ABSOLUTE_EXISTING_PROVIDER_HOME \
  --agent-config ABSOLUTE_PRIVATE_CONFIG_FILE \
  --evidence-recovery-frontier-file ABSOLUTE_FUTURE_FRONTIER_FILE \
  --evidence-recovery-frontier-trust-file ABSOLUTE_FUTURE_TRUST_FILE \
  --lifetime-seconds 43200
```

The parent directory, executable, configuration, and provider home must be canonical and owned by the current Unix user. Writable shared directories, symlinks, hard-linked input files, public configuration files, and overlapping provider/task roots are rejected. The task root must not already exist. A partial attempt remains on disk for diagnosis and is never silently reopened or retried. The new task root and workspace are private; registration creates a separate agent home, and the configuration is written through a new private file descriptor, then synchronized along with its parent directory. Only the explicitly supplied configuration is copied. Provider credentials remain at the original store under Agentd's borrowed-auth capability and policy checks.

The launcher publishes `launch-prepared.json` after registration, before external evidence preparation or child startup and `launch-ready.json` only after the actual supervisor health probe accepts the child. The ready receipt includes the control and AppServer sockets, workspace, private home, agent ID, binary/configuration SHA256 values, process ID, **spawn generation**, and registry generation. Clients must bind to the spawn generation: the registry generation may advance when the lifecycle becomes Running. A receipt records an observation; clients must still verify current health and the normal protocol identity before sending work.

## External recovery preparation and authorization

The two recovery paths are required in both borrowed-provider and local-provider modes. They must be distinct, initially absent, and outside the entire task root. Their existing parent directories must be canonical, privately owned by the current Unix user, and retained throughout preparation. Do not provide files from a previous task or generation. The launcher rejects preexisting, partial, exposed, aliased, replaced, or oversized publications.

After `launch-prepared.json` appears, an external owner must use its exact `prepare_image_argv` with the same Agentd executable to run the existing `--prepare-evidence-recovery-image initialize` interface for this stopped registry generation. That operation uses Agentd's existing writer ownership and does not require releasing the launcher's Supervisor flock. Its returned image facts are unsigned observations, not startup authority. The external recovery authority must verify those actual facts and publish the corresponding complete frontier and signer-trust JSON at the two supplied paths, using private immutable files and atomic publication. The launcher does not create, sign, or substitute either authorization input.

The launcher retains the stopped registry record and private directory identities while waiting. It then passes the two bound file paths to Agentd's current preflight and runtime recovery verifier, which must accept the real image, writer, root, trust and recovery floor before normal startup. Registry spawn generation and frontier recovery generation are separate identities; neither is used as a substitute for the other. The prepared receipt or file-observation hashes alone do not authorize startup. Missing external inputs, expired startup time, malformed or drifting files, a changed registry record, and failed Agentd verification all fail the attempt without a ready receipt. The original 120-second startup allowance covers external preparation, authorization publication, launch and actual health readiness together; it is not restarted between phases.

The explicit borrowed-provider entry requires the accepted AppServer `BorrowedProviderAuthStore` capability. Agentd validates that capability against this runtime home and workspace and retains the same evidence owner, runtime profile and shutdown path as its default entry. Supplying a provider store does not bypass evidence recovery, copy credentials, or grant inference or learning authority. Local-provider mode still supplies no borrowed credentials and uses the same recovery admission.

## Lifecycle ownership

Both actual Fleet socket paths pass the host standard library's Unix socket address validation before the task root is created. Use a short task root, particularly on macOS; evidence can live elsewhere. The receipt records both socket path byte counts including the terminating NUL.

The prepared owner acquires the same `fleet/run/supervisor.lock` flock used by the ordinary daemon immediately after fleet initialization and before registration or startup. It retains that exact lock through readiness, polling, shutdown, and the exit receipt; a second ordinary daemon cannot own the same fleet concurrently.

The foreground owner keeps polling the original child. It leaves on the first child exit, generation change, lifecycle fault, startup timeout, signal, or configured lifetime. It never submits or retries a turn. The lifetime starts after readiness, is limited to 86,400 seconds, and excludes the 120-second startup allowance. Shutdown acts only through this supervisor's owned process handle, with bounded stop and kill phases. `launch-exit.json` records whether the original child was confirmed stopped. A process crash or failed termination is not reported as successful shutdown.

This executable creates no inference grant, FinalUse issuer, learning trust, ledger writer, Observer, or proof-of-useful-work claim. A caller must supply the separately authorized production capabilities required by its actual native operation.
