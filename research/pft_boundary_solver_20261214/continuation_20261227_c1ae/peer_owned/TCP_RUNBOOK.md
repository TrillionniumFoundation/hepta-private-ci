# Two-host TCP owner experiment

This is one separately frozen trusted-LAN experiment. It retains the original
200 updates, 201 evaluations, 96 shared rows, objective, parameter partitions and
MAX/SUM/PREPARED/COMMITTED/FINAL protocol. It is vocabulary model parallelism,
not private-example federated learning. There is no stablepair optimization here.

## Freeze and stage before dispatch

The controller pins the new Git commit externally, checks all source hashes in
TCP_PROTOCOL.json, and records that commit as TCP_SOURCE_COMMIT. No current branch
head is hardcoded. Compute TCP_PROTOCOL_SHA256 from the final protocol bytes.
Distribute the frozen directory through the existing trusted SSH path. Each host
needs all nine listed Python files, the original PROTOCOL.json and
SYNTHETIC_CHECKS.json, BLAS1_PROTOCOL.json, TCP_PROTOCOL.json and this runbook.

Use new task directories outside the old output trees. Copy only the exact
block_0.npz to TCP_STAGE_0 and block_1.npz to TCP_STAGE_1. Do not copy or replace
the old MANIFEST.json. The launcher creates a new global-identity manifest whose
run_id binds the TCP protocol, original run and frozen block/teacher identities;
only the owned block must be locally present. No peer needs FIT or teacher.npz.

Run each owner under the existing runtime with CPUQuota=100%, MemoryMax=1 GiB,
and at least two allowed logical CPUs. The wrapper restricts affinity to exactly
two, sets BLAS/OMP/MKL threads to one and checks actual OpenBLAS getters. It reads
its own cgroup-v2 cpu.max and memory.max; missing, unlimited or different values
fail before connection. Do not alter a firewall, existing listener or service.

## Single connection and original training

Prepare both machines first. On ROG, with previously observed private IPs:

    python3 -B "$TCP_SOURCE/tcp_peer.py" --peer 0 --stage "$TCP_STAGE_0" \
      --out "$TCP_OUT_0" --source-commit "$TCP_SOURCE_COMMIT" \
      --protocol-sha256 "$TCP_PROTOCOL_SHA256" \
      --bind-ip "$ROG_PRIVATE_IP" --expected-peer-ip "$PEER1_OBSERVED_SOURCE_IP"

The controller reads READY.json while the process is alive. It checks the new
run_id/protocol and uses the actual ephemeral port; no port scanning or guessing.
Peer 0 listens once with backlog 1 and a 60-second acceptance deadline. Dispatch
peer 1 within that window using the explicit READY IP/port:

    python3 -B "$TCP_SOURCE/tcp_peer.py" --peer 1 --stage "$TCP_STAGE_1" \
      --out "$TCP_OUT_1" --source-commit "$TCP_SOURCE_COMMIT" \
      --protocol-sha256 "$TCP_PROTOCOL_SHA256" \
      --connect-ip "$READY_IP" --connect-port "$READY_PORT"

Peer 1 has a 10-second connect timeout. Both set and read back TCP_NODELAY=1.
The connected descriptor is detached into unchanged train.main --mode peer.
The core phase deadline remains 30 seconds. A 300-second core-call alarm and
the external runtime's bounded supervision preserve failure evidence where
possible; provision an external owner lifetime of at least 420 seconds so normal
connect/core deadlines can unwind. No retries, reconnects or resumed fitting.

## Recovery, controller timing and qualification

Wait for both actual process exits. Copy the entire peer-1 output tree to ROG by
the existing SSH path, including its final MANIFEST, WRAPPER, all small journals,
all checkpoint files and gradients. Preserve failed trees; do not run a new fit.
The qualifier verifies every manifest member before trusting recovered arrays.

The external controller creates a real JSON receipt with schema
pft-tcp-controller-receipt-v1, tcp_run_id, tcp_protocol_sha256, source_commit,
node_exit_codes {"0": 0, "1": 0}, controller_elapsed_seconds,
includes_dispatch_and_polling true, elapsed_scope text, and transfer_accounting.
The latter must contain scope text and ssh_wire_bytes (null when not measured).
Populate exit codes from actual runtime returns and elapsed from one controller
clock spanning dispatch and polling. State whether staging and evidence recovery
are included, or report their separate costs. Never merge remote monotonic clocks.
Delayed dispatch, listener waiting and controller polling cannot be relabeled
as pure training time; retain the precise elapsed_scope.

Run the qualifier in a separate bounded ROG job: CPUQuota=200%, MemoryMax=1 GiB,
two logical CPUs and BLAS/OMP/MKL=1. It sets and observes the thread/affinity
profile, reads its actual cgroup limits before/after, and has a 300-second alarm.
This audit cost is separate from both peer-training costs.

    python3 -B "$TCP_SOURCE/qualify_tcp.py" --peer0 "$TCP_OUT_0" \
      --peer1 "$TCP_RECOVERED_OUT_1" --original-outputs "$PFT_ORIGINAL_OUTPUTS" \
      --inputs "$PFT_ORIGINAL_FIT_INPUTS" --controller-receipt "$TCP_CONTROLLER_RECEIPT" \
      --out "$TCP_QUALIFICATION_OUT" --source-commit "$TCP_SOURCE_COMMIT" \
      --protocol-sha256 "$TCP_PROTOCOL_SHA256"

Qualification adds one independent 96-row terminal audit, not another fit.
It reports six checkpoint differences, full-logit difference, original objective
and gradient diagnostics, two distinct recorded host/boot identities, actual
resource observations and all 1606 sent-frame pairings. The 803 sequential
exchanges and 816544 application send bytes exclude TCP/IP, retransmission,
SSH staging/recovery, controller traffic and logging; unknown costs stay unknown.

WRAPPER, READY, raw RESULTS, stdout and controller receipts are private: endpoints,
argv and paths must not be uploaded as public evidence. PUBLIC_RESULTS.json uses
selected fields and preserves original private receipt SHA identities. Inspect
any additional publication copy for private paths. This LAN experiment does not
provide transport authentication/privacy, fault consensus, general convergence,
WAN scalability, or a randomized speed comparison across different hardware.
