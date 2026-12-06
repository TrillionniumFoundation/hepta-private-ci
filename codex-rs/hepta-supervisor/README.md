# Isolated operator agent launcher

`hepta-agent-launch` owns the ordinary lifecycle of one agent in a new local task root. It uses `FleetRegistry::initialize`, `register`, and `Supervisor::start`; the operator never constructs registry or lifecycle JSON. The existing `hepta-supervisord` and user services retain their existing behavior.

```text
hepta-agent-launch \
  --task-root ABSOLUTE_NEW_DIRECTORY \
  --agent-id CANONICAL_UUID \
  --agentd-bin ABSOLUTE_EXECUTABLE \
  --borrowed-provider-auth-store ABSOLUTE_EXISTING_PROVIDER_HOME \
  --agent-config ABSOLUTE_PRIVATE_CONFIG_FILE \
  --lifetime-seconds 43200
```

The parent directory, executable, configuration, and provider home must be canonical and owned by the current Unix user. Writable shared directories, symlinks, hard-linked input files, public configuration files, and overlapping provider/task roots are rejected. The task root must not already exist. A partial attempt remains on disk for diagnosis and is never silently reopened or retried. The new task root and workspace are private; registration creates a separate agent home, and the configuration is written through a new private file descriptor, then synchronized along with its parent directory. Only the explicitly supplied configuration is copied. Provider credentials remain at the original store under Agentd's borrowed-auth capability and policy checks.

The launcher publishes `launch-prepared.json` before starting the child and `launch-ready.json` only after the actual supervisor health probe accepts the child. The ready receipt includes the control and AppServer sockets, workspace, private home, agent ID, binary/configuration SHA256 values, process ID, **spawn generation**, and registry generation. Clients must bind to the spawn generation: the registry generation may advance when the lifecycle becomes Running. A receipt records an observation; clients must still verify current health and the normal protocol identity before sending work.

Both actual Fleet socket paths pass the host standard library's Unix socket address validation before the task root is created. Use a short task root, particularly on macOS; evidence can live elsewhere. The receipt records both socket path byte counts including the terminating NUL.

The prepared owner acquires the same `fleet/run/supervisor.lock` flock used by the ordinary daemon immediately after fleet initialization and before registration or startup. It retains that exact lock through readiness, polling, shutdown, and the exit receipt; a second ordinary daemon cannot own the same fleet concurrently.

The foreground owner keeps polling the original child. It leaves on the first child exit, generation change, lifecycle fault, startup timeout, signal, or configured lifetime. It never submits or retries a turn. The lifetime starts after readiness, is limited to 86,400 seconds, and excludes the 120-second startup allowance. Shutdown acts only through this supervisor's owned process handle, with bounded stop and kill phases. `launch-exit.json` records whether the original child was confirmed stopped. A process crash or failed termination is not reported as successful shutdown.

This executable creates no inference grant, FinalUse issuer, learning trust, ledger writer, Observer, or proof-of-useful-work claim. A caller must supply the separately authorized production capabilities required by its actual native operation.
