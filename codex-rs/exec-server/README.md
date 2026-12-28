# codex-exec-server

`codex-exec-server` is the library backing `codex exec-server`, a small
JSON-RPC server for spawning and controlling subprocesses through
`codex-utils-pty`.

It provides:

- a CLI entrypoint: `codex exec-server`
- a Rust client: `ExecServerClient`
- a small protocol module with shared request/response types

This crate owns the transport, protocol, and filesystem/process handlers. The
top-level `codex` binary owns hidden helper dispatch for sandboxed
filesystem operations and `codex-linux-sandbox`.

## Transport

The server speaks the exec-specific `codex-exec-server-protocol` message
envelope on the wire.

The CLI entrypoint supports:

- `ws://IP:PORT` (default)
- `--remote URL --environment-id ID [--name NAME]`
- `forward --connect ws://HOST:PORT --remote URL --environment-id ID`

Remote mode registers the local exec-server with the environment registry,
then reconnects to the service-provided rendezvous websocket as the environment.
Remote communication uses the Noise relay contract; the registry and harness
must support it.
Forward mode uses the same registration and Noise relay, but opens an independent
WebSocket connection to the destination exec-server for each authenticated
harness stream. Complete message payloads pass unchanged in both directions;
the forwarder does not parse RPCs, initialize sessions, or execute requests.
The destination owns session IDs, processes, and session resumption.
Disconnecting either side closes its peer and resets the remote stream. The
existing harness reconnect flow can then resume a retained destination session.
The forwarder does not replay requests or persist execution state, so recovery
is limited by the destination's session and process-output retention.
It uses the standard Codex ChatGPT sign-in state; run `codex login` first when
remote registration needs authentication. Containerized callers that receive an
Agent Identity JWT in `CODEX_ACCESS_TOKEN` can opt into that auth path with
`--use-agent-identity-auth`; Codex then registers an Agent task and sends the
derived AgentAssertion headers on the registry request.

Alternatively, API users can instead use `CODEX_API_KEY`;
Codex sends it as a bearer token on the registration request. For example:

```sh
CODEX_API_KEY="$OPENAI_API_KEY" \
codex exec-server \
  --remote ... \
  --environment-id "$ENVIRONMENT_ID"
```

Wire framing:

- local websocket: one JSON-RPC message per websocket message
- Noise remote websocket: binary protobuf relay frames carrying encrypted payloads

## Remote Relay Message Format

In remote mode, the harness and environment communicate through rendezvous using
`codex.exec_server.relay.v1.RelayMessageFrame`; the checked-in schema is in
`src/proto/codex.exec_server.relay.v1.proto`. The relay frame carries stream
identity plus endpoint-owned reliability metadata:

```text
version
stream_id
traceparent       // optional W3C parent on the first frame of a traced request
tracestate        // optional W3C vendor state paired with traceparent
body              // handshake | data | ack_frame | resume | reset | heartbeat
ack               // highest contiguous peer segment seq received
ack_bits          // bitset for peer segment seqs after ack
seq               // data only: segment sequence number
segment_index     // data only: 0-based index within message
segment_count     // data only: number of segments in message
payload           // handshake bytes or encrypted data record
next_seq          // resume only: next sender seq
reason            // reset only: reset reason
```

`stream_id` identifies one virtual harness/environment JSON-RPC session on the
environment websocket. The harness generates a UUIDv4 `stream_id`; the environment
demuxes frames by `stream_id` and runs an independent `ConnectionProcessor` per
stream.

Use segment-level sequence numbers for reliability:

```text
seq = 0, 1, 2, 3, ...
```

Use contiguous segment sequence ranges to identify and stitch a segmented
application message:

```text
message_start_seq = seq - segment_index
segment_index = 0
segment_count = 1
```

`message_start_seq` is derived by the receiver, not sent on the wire. For
unsplit messages, `message_start_seq == seq`, `segment_index == 0`, and
`segment_count == 1`.

Use cumulative `ack` plus fixed-size `ack_bits` instead of variable ack ranges:

```text
ack = highest contiguous received segment seq
bit i in ack_bits acknowledges seq = ack + 1 + i
```

Send `ack` and `ack_bits` redundantly on every outbound frame. Acks are not
themselves acked. Acks, retries, duplicate suppression, segmentation, and
reassembly are endpoint responsibilities; rendezvous only routes relay frames
by `stream_id`.

## Lifecycle

Each connection follows this sequence:

1. Send `initialize`, declaring `processExitObservationV1: true` for process access.
2. Wait for the response and require its `processExitObservationV1: true` acknowledgement.
3. Send `initialized`.
4. Call process or filesystem RPCs.

Older clients may initialize a new filesystem-only session without the field.
That connection cannot use any `process/*` method or resume an existing session.
Missing or false confirmation is not a process exit, cleanup acknowledgement,
or permission to start a replacement process.

Requests run sequentially by default. Pass `--concurrent-requests <COUNT>` to
enable concurrent processing.

If the server receives any notification other than `initialized`, it replies
with an error using request id `-1`.

A disconnected connection detaches its session. The existing production session
retention window is 30 seconds; a confirmed client can resume the same retained
session before it expires. Session expiry and explicit server shutdown retain
their existing cleanup behavior. Neither is proof of a known native exit, and
these in-memory records do not survive a server restart.

## API

### Cancellable HTTP streams

`http/requestCancellableV1` uses the existing HTTP request envelope and requires
`streamResponse: true`. The Rust streaming client uses this versioned method
and never falls back to ordinary `http/request` on an older executor. Buffered
HTTP requests retain their existing method, route, headers and proxy policy.

The client generates a stream ID that is never reused during its lifetime and
captures the physical RPC connection that owns it. `http/cancelRequestV1`
accepts `{ "requestId": "http-1" }` on that same connection. Its result is
`"cancelled"` only after the original request future or body producer has been
dropped. `"notActive"` means no owner matched; it does not attest to cancellation.
The registry admits at most 256 simultaneous streams and bounds IDs to 128 bytes.

Consumer drop, cancellation before headers, malformed sequencing, local
recovery failure and body backpressure schedule this cleanup. A failed cleanup RPC closes the captured
connection without reconnecting. Dropping an unpolled or interrupted cleanup
task also closes only that original connection. The acknowledgement deadline is
five seconds from scheduling cleanup; expiry is recorded as an unknown cancellation outcome
and closes only that captured connection. It does not change the HTTP timeout.
Dropping a client stream schedules cleanup;
it does not synchronously acknowledge completion. Cancellable HTTP requests
remain cancellable while queued and run on a single HTTP lane in Inline mode,
so the connection can process their cleanup without waiting for HTTP headers.
Existing configured concurrent request limits still govern ordinary admission.
These lifecycle guarantees do not provide an OAuth destination-address policy.

### `initialize`

Initial handshake request.

Request params:

```json
{
  "clientName": "my-client",
  "processExitObservationV1": true
}
```

Response:

```json
{
  "sessionId": "00000000-0000-4000-8000-000000000001",
  "processExitObservationV1": true,
  "environmentInfo": {
    "shell": { "name": "bash", "path": "/bin/bash" },
    "cwd": "file:///workspace"
  }
}
```

`environmentInfo` contains the same executor metadata returned by
`environment/info`, so clients can use it without a second request.

Rust clients cache this metadata for the client's lifetime, including session
resumption. If initialization omits it, the first metadata request fetches and
caches `environment/info`.

### `initialized`

Handshake acknowledgement notification sent by the client after a successful
`initialize` response.

Params are currently ignored. Sending any other notification method is treated
as an invalid request.

### `process/start`

Starts a new managed process.

Request params:

```json
{
  "processId": "proc-1",
  "argv": ["bash", "-lc", "printf 'hello\\n'"],
  "cwd": "file:///absolute/working/directory",
  "env": {
    "PATH": "/usr/bin:/bin"
  },
  "tty": true,
  "pipeStdin": false,
  "arg0": null
}
```

Field definitions:

- `processId`: caller-chosen stable id for this process within the connection.
- `argv`: command vector. It must be non-empty.
- `cwd`: `file:` URI for the child process working directory.
- `env`: environment variables passed to the child process.
- `tty`: when `true`, spawn a PTY-backed interactive process.
- `pipeStdin`: when `true`, keep non-PTY stdin writable via `process/write`.
- `arg0`: optional argv0 override forwarded to `codex-utils-pty`.

Response:

```json
{
  "processId": "proc-1"
}
```

Behavior notes:

- Reusing an existing `processId` is rejected.
- PTY-backed processes accept later writes through `process/write`.
- Non-PTY processes reject writes unless `pipeStdin` is `true`.
- Output is streamed asynchronously via `process/output`.
- Exit is reported asynchronously via `process/exited`.
- Losing the original native exit observation emits `process/indeterminate`;
  it does not report an exit code or authorize reusing the process ID.

### `process/read`

Reads buffered output and terminal state for a managed process.

Request params:

```json
{
  "processId": "proc-1",
  "afterSeq": null,
  "maxBytes": 65536,
  "waitMs": 1000
}
```

Field definitions:

- `processId`: managed process id returned by `process/start`.
- `afterSeq`: optional sequence number cursor; when present, only newer chunks
  are returned.
- `maxBytes`: optional response byte budget.
- `waitMs`: optional long-poll timeout in milliseconds.

Response:

```json
{
  "chunks": [],
  "nextSeq": 1,
  "exited": false,
  "exitCode": null,
  "closed": false,
  "failure": null
}
```

When the original exit observer is lost, a read returns `exited: false`,
`exitCode: null`, and `closed: false`, plus an optional field such as:

```json
"indeterminate": { "seq": 2, "reason": "exitObservationLost" }
```

The sequence identifies the actual retained unknown-observation event. It is
not inferred from a gap in output. A paginated output response can end before
that sequence. A complete replay must account for that exact event and every
remaining output sequence; it cannot use an unknown status to fill other gaps.
The field is omitted for normal processes, preserving their previous wire shape.
`closed: true` requires an observed exit code and output EOF. A transport failure
may be reported in `failure`, but is not evidence for either fact. Previously
observed exit codes, including `-1`, remain actual codes after a later failure.

A client-side replay or transport diagnostic does not discard the original
process route. Reads on the same usable connection and later lifecycle
notifications remain available. The first diagnostic is retained while actual
exit and output-close observations are recorded separately. Recording those
facts never advances over missing output or invents replay events. A route can
be removed after its ordered close, or after a failed replay is followed by
independently validated terminal evidence for that same process. A cancellation,
start error, termination acknowledgement, or handle unregister request alone
does not establish those facts.

### `process/write`

Writes raw bytes to a running process stdin.

Request params:

```json
{
  "processId": "proc-1",
  "chunk": "aGVsbG8K"
}
```

`chunk` is base64-encoded raw bytes. In the example above it is `hello\n`.

Response:

```json
{
  "status": "accepted"
}
```

Behavior notes:

- Writes to an unknown `processId` are rejected.
- Writes to a non-PTY process are rejected unless it started with `pipeStdin`.
- An indeterminate process rejects new stdin writes. Retrying a previously
  accepted `writeId` only acknowledges that original write and does not enqueue
  the bytes again.

### `process/terminate`

Terminates a running managed process.

Request params:

```json
{
  "processId": "proc-1"
}
```

Response:

```json
{
  "running": true
}
```

If the process is already unknown or already removed, the server responds with:

```json
{
  "running": false
}
```

A successful termination response acknowledges a cleanup request on the
original handle; it does not certify native exit. Unknown exit observation,
output EOF alone, a failed Read RPC, and a lost cleanup acknowledgement do not
release a retained process owner or make its ID reusable. The ordinary exited
retention timer starts only after both an actual exit and output closure.
These guarantees apply while the owning server/session runtime remains retained;
there is no durable process fence or recovery owner across server restart.

Core unified execution retains the same process entry and reserved ID on an
unconfirmed exit. Its LRU policy cannot free capacity using a cleanup ACK, and
new execution is refused while an unconfirmed failure is retained. Confirming
cleanup uses the existing 150 ms grace period for one retained Read and observing
the same handle under one absolute deadline. This does not add a timeout to the
cleanup request itself. The command item can finish as failed with a null exit
code without asserting that its process exited. That canonical completed item
has no legacy `ExecCommandEnd` projection: the legacy event requires an integer
exit code, so emitting it would invent an observation. Legacy-only consumers
must not interpret the absence of an end event as permission to reuse a process.
MCP closes its failed transport
without treating an unknown exit or disconnected event stream as native EOF.

## Notifications

### `process/output`

Streaming output chunk from a running process.

Params:

```json
{
  "processId": "proc-1",
  "seq": 1,
  "stream": "stdout",
  "chunk": "aGVsbG8K"
}
```

Fields:

- `processId`: process identifier
- `seq`: per-process output sequence number
- `stream`: `"stdout"`, `"stderr"`, or `"pty"`
- `chunk`: base64-encoded output bytes

### `process/exited`

Final process exit notification.

Params:

```json
{
  "processId": "proc-1",
  "seq": 2,
  "exitCode": 0,
  "sandboxDenied": false
}
```

`sandboxDenied` lets streaming clients preserve executor-side sandbox denial
detection without issuing a final `process/read` request. Clients recover it
with `process/read` if a confirmed peer omits the optional field.

### `process/indeterminate`

The original native exit observer ended without an exit status:

```json
{
  "processId": "proc-1",
  "seq": 2,
  "reason": "exitObservationLost"
}
```

The event shares the process sequence with output and known-exit events. The
server retains the same owner, output, and process ID, and accepts cleanup on
that handle. It does not emit `process/exited` or `process/closed` for this loss.
Output may still arrive; there is no automatic restart or replacement process.

Process access requires both sides to confirm `processExitObservationV1` during
initialization. An older client ignores this notification but can mistake its
sequence for a recovery gap and then synthesize a terminal failure. Therefore
the server refuses its process calls before creating a process, and refuses an
undeclared resume before attaching to the retained session. Filesystem calls on
a new legacy session retain their existing behavior.

An updated client refuses an absent or false acknowledgement before sending
`initialized` or starting a process. This also prevents it from accepting a
fabricated `-1` from an older server as if that server supported the contract.
The reader continues draining during initialization so an early notification
burst cannot block the acknowledgement. It does not publish unconfirmed process
notifications or invoke their network-policy decider. After a successful resume,
the existing retained `process/read` restores the sequence from the same owner;
its existing retention and gap checks still apply. A missing or false response,
a different session ID, or a failed initialization leaves that connection's
process-observation gate closed. An explicit resume also checks the requested
session ID before caching any returned ID, including on a fresh client without
a previously cached session. An updated Rust client rejects the whole connection
when the acknowledgement is absent or false, so that client cannot use filesystem
RPCs against an unconfirmed older server. This differs from an older client's
new filesystem-only session on an updated server.
The known-exit message shape and real codes, including `-1`, remain unchanged
between confirmed peers. This compatibility declaration is not an authorization
credential and does not upgrade an old peer. This exec-server protocol is
separate from app-server's process capability negotiation and its generated
app-server schemas.

### `process/closed`

Notification emitted after the process has exited and all output streams have
closed. Buffered output and terminal state remain available through `process/read`
during the retention period. The process ID remains reserved until the retained
entry is evicted; `process/closed` is not an eviction notification. After eviction,
`process/read` reports an unknown process ID and the ID can be reused.

Params:

```json
{
  "processId": "proc-1",
  "seq": 3
}
```

## Filesystem RPCs

Filesystem methods require valid `file:` URI strings and return JSON-RPC errors
for invalid or unavailable paths. Native absolute path strings are rejected;
callers must convert them to `file:` URIs before sending requests:

- `fs/readFile`
- `fs/readFileAuthorized` (bounded reads with a required sandbox and the
  `stableHandleAuthorizedRead` capability)
- `fs/open`, `fs/readBlock`, and `fs/close` (internal transport for
  `ExecutorFileSystem::read_file_stream`)
- `fs/writeFile`
- `fs/createDirectory`
- `fs/getMetadata`
- `fs/canonicalize`
- `fs/readDirectory`
- `fs/remove`
- `fs/copy`

Ordinary filesystem requests accept an optional `sandbox` object; authorized
reads require one. When an ordinary request contains a `ReadOnly` or
`WorkspaceWrite` policy, the operation runs in a
hidden helper process launched from the top-level `codex` executable and
prepared through the shared sandbox transform path. Helper requests and
responses are passed over stdin/stdout.

Authorized reads keep the initial file descriptor alive while admitting a
second descriptor against the resolved physical path and permission policy.
The Linux implementation uses `O_PATH` for both path opens without opening an
unchecked object for I/O. Only a private descriptor already proved regular is
converted through its kernel proc link to a readable handle and checked again;
the conversion never falls back to opening the caller's path.
Linux requires a successful runtime probe of `openat2` link-resolution flags,
descriptor paths, mount identity, and single-link regular-file checks; a kernel
without these primitives advertises no capability and rejects the operation.
Namespace, mount, device/inode and physical-path mismatches reject admission.
Reads after admission use only the admitted descriptor, so later replacement or
hardlink creation does not redirect an authorized read. Linux checks link count
after opening; this does not provide Darwin's atomic `O_UNIQUE` semantics.

## Errors

The server returns JSON-RPC errors with these codes:

- `-32600`: invalid request
- `-32602`: invalid params
- `-32603`: internal error
- `-32005`: filesystem execution is unsupported; current helper and remote clients preserve the error kind without interpreting message text.

Authorized-read permission and bound failures retain these existing codes and
carry version-1 metadata identifying `fs/readFileAuthorized` and the failure
kind (`permissionDenied` or `boundExceeded`). Clients recognize that metadata
only when its method, version, kind, and error code agree, then return a fixed
redacted error. Unrecognized metadata keeps the legacy error handling.

For compatibility with older authorized-read peers, clients also accept the
legacy `-32012` bound code as a fixed `InvalidData` error. Current servers do
not emit that code. The existing exact-message `-32603` bound fallback remains;
neither compatibility path forwards arbitrary remote error messages.

Typical error cases:

- unknown method
- malformed params
- empty `argv`
- duplicate `processId`
- writes to unknown processes
- writes to non-PTY processes
- sandbox-denied filesystem operations

## Rust surface

The crate exports:

- `ExecServerClient`
- `ExecServerError`
- `ExecServerClientConnectOptions`
- `RemoteExecServerConnectArgs`
- protocol request/response structs for process and filesystem RPCs
- `DEFAULT_LISTEN_URL` and `ExecServerListenUrlParseError`
- `ExecServerRuntimePaths`
- `run_main()` for embedding the websocket server
- `RemoteEnvironmentConfig` and `run_remote_environment()` for embedding remote
  registration mode

Callers must pass `ExecServerRuntimePaths` and an explicitly configured
`HttpClientFactory` to `run_main()`. The top-level `codex exec-server` command
builds these paths from the `codex` arg0 dispatch state and resolves its HTTP
client factory from the effective Codex configuration.
`RemoteEnvironmentConfig::new(...)` also takes the auth provider and HTTP client
factory that remote registration mode should use; the CLI builds the auth
provider from Codex auth state before starting remote mode.

## Example session

Initialize:

```json
{"id":1,"method":"initialize","params":{"clientName":"example-client","processExitObservationV1":true}}
{"id":1,"result":{"sessionId":"00000000-0000-4000-8000-000000000001","processExitObservationV1":true,"environmentInfo":{"shell":{"name":"bash","path":"/bin/bash"},"cwd":"file:///tmp"}}}
{"method":"initialized","params":{}}
```

Start a process:

```json
{"id":2,"method":"process/start","params":{"processId":"proc-1","argv":["bash","-lc","printf 'ready\\n'; while IFS= read -r line; do printf 'echo:%s\\n' \"$line\"; done"],"cwd":"file:///tmp","env":{"PATH":"/usr/bin:/bin"},"tty":true,"pipeStdin":false,"arg0":null}}
{"id":2,"result":{"processId":"proc-1"}}
{"method":"process/output","params":{"processId":"proc-1","seq":1,"stream":"stdout","chunk":"cmVhZHkK"}}
```

Write to the process:

```json
{"id":3,"method":"process/write","params":{"processId":"proc-1","chunk":"aGVsbG8K"}}
{"id":3,"result":{"status":"accepted"}}
{"method":"process/output","params":{"processId":"proc-1","seq":2,"stream":"stdout","chunk":"ZWNobzpoZWxsbwo="}}
```

Terminate it:

```json
{"id":4,"method":"process/terminate","params":{"processId":"proc-1"}}
{"id":4,"result":{"running":true}}
{"method":"process/exited","params":{"processId":"proc-1","seq":3,"exitCode":0,"sandboxDenied":false}}
{"method":"process/closed","params":{"processId":"proc-1","seq":4}}
```
