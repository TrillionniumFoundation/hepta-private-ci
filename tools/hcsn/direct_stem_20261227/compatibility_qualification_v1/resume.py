"""One fresh-process continuation; no prefix generator or prefix input reads."""
import os
from pathlib import Path
import numpy as np
import torch

from ..session_state_v1 import load_snapshot
from .evidence import bounded, digest, pinned_json
from .model_checks import Meter, call, load_bound, make_binding, need, parameter_digest


def run(args, evidence):
    request = pinned_json(args.request, args.request_sha)
    need(set(request) == {"parent_pid", "checkpoint", "snapshot", "suffix", "binding",
                         "state_sha256"}, "resume request fields")
    need(request["parent_pid"] != os.getpid(), "fresh PID required")
    meter = Meter()
    evidence.live["meter"] = meter.totals
    rng = torch.random.get_rng_state().clone()
    model, loaded, inventory = load_bound(request["checkpoint"], "resume_loader", meter, evidence)
    binding = make_binding(model, loaded)
    need(binding == request["binding"], "actual child model/profile binding")
    snapshot = request["snapshot"]
    data = bounded(snapshot["path"])
    need(digest(data) == snapshot["sha256"], "snapshot file identity")
    b, ready, receipt = load_snapshot(snapshot["path"], expected_binding=binding,
                                     expected_next_event_index=2)
    actual_state = dict(b=digest(b.tobytes()), ready=digest(ready.tobytes()))
    need(actual_state == request["state_sha256"], "exact exported state readback")
    evidence.arrays("restored_state.npz", dict(b=b, ready=ready))
    suffix = evidence.read_array(request["suffix"]["path"], request["suffix"]["sha256"],
                                 "suffix_only", (2, 3, 32))
    before = parameter_digest(model)
    state = [(torch.from_numpy(b[i].copy()), torch.from_numpy(ready[i].copy())) for i in range(2)]
    result, _ = call(model, suffix, state, meter, evidence, "resumed_suffix")
    after = parameter_digest(model)
    need(before == after, "resume parameters unchanged")
    need(torch.equal(rng, torch.random.get_rng_state()), "child RNG unchanged")
    expected = dict(root_entries=1, root_completed=1, linear_entries=16,
                    dense_macs=219648, cell_updates=768, returned_tensor_bytes=4256)
    need(meter.totals == expected, "fresh continuation cost")
    meter.detach()
    report = dict(schema="hepta.direct-stem.compatibility.resume.v1", passed=True,
                  pid=os.getpid(), parent_pid=request["parent_pid"],
                  binding=binding, snapshot_receipt=receipt, restored_state=actual_state,
                  loader=loaded, inventory=inventory, meter=meter.snapshot(),
                  output=str(evidence.root/"private/resumed_suffix.npz"),
                  parameter_before=before, parameter_after=after,
                  cpu_rng_unchanged=True, prefix_generator_calls=0,
                  input_reads=list(evidence.input_reads), raw_prefix_read_allowed=False,
                  scope="Input-reader coverage, not an OS filesystem capability sandbox.")
    evidence.json("RESUME_RESULT.json", report)
    return report
