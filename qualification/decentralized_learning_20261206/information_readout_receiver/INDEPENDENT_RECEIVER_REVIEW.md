# Independent static review of receiver-only replay

Reviewer: chain_pouw_audit. Read-only review; no simulation, fitting, guard run, source mutation or native Rust job was performed.

Reviewed source:

- information_readout_receiver/receiver.py SHA256 9914558b716f8392c37c7a1206484e65afa5d02cc7303647fa24a9f9ad9796b6
- information_readout_receiver/trace_decoder.py SHA256 16b1f494befacb58beccab7f57139369cbba66eaddd8b1a7768ddc347003fde5
- event_message_quality/message_policy.py SHA256 bd9fe3668265f785c41d73bf9196511b669415e619e599f5479c655a500ae78e
- Upstream 951e6f06b6b5a0595a3714df7767426f8e71c546, qualification/hcsn_continuation_20261205/dynamic_network/deployment_precision/backend.py.

For the pinned HCSN model, step32 evolves each cell independently after receiving its drive. check_profile permits the sink to receive only the local query and summaries from ports 0, 1 and its own port 7. replay_transcript uses the actually received payloads, receipt mask and local query; it does not accept labels, raw source observations, marker, onset, width or policy. Unreceived payload slots must be positive zero. The recorder captures summaries before the same step call and filters them with the original simulator's actual sent mask. No source-field bypass was found in the reviewed V0 replay path.

The sink keeps the original batch/cell/state shape and the 24-coordinate reduction. This supports reproducing the same calculation; it is not a stand-alone proof of bitwise identity across arbitrary NumPy/BLAS backends, thread settings or model objects. Every claimed exact replay must be conditional on the frozen model/code/environment and the actual guard result for that data. check_profile checks dimensions, dtypes and graph zeros, not the purity or source identity of an arbitrary Python model object.

T is a final-time readout of all 40 received slots. The local query is already available from step 30, so using it at the final readout is causal under this declared task. This does not justify a claim about earlier online predictions.

The receipt mask is legitimate receiver timing information and can carry information about source events. The stated 144-byte limit is logical payload accounting; headers, sender/slot identifiers, timing, transport and absence observations must not be silently included in a claim of 144 total wire bytes or a channel with no timing information.

capture also returns full_state32 for audit comparison. The T decoder must continue to be built solely through transcript_features(record). Passing that audit-only full state, event labels or generator metadata into feature preparation would break the reviewed boundary.

Conclusion: no blocking source-value, marker, onset or future-relative-to-final-time bypass was found in the specific reviewed path. Exact numerical replay and any prediction improvement remain unverified until the independent guard/fit/fresh phases execute.
