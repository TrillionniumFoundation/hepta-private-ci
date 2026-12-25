# Local retail withdrawal exercise

This is a development exercise on the previously published student A panel.
The original A scores are known. No independent test or incentive is implied.
Only the frozen feedback and A rosters may be used to construct tasks. The
public account index and archive exclusion rule stay fixed, including after
a teacher is removed. This is a conditional retraining comparison.

The [separate reference pass](register.py) runs the original student training
code on public records. It knows the entire training inventory. Its
[registration](registration.json) pins 16 source by task slots, two independent
feedback runs and five coefficient digests. The canonical JSON root is
`0698e233c82f30b560c831e7f8c88e0b0c6b49e58724cf4d670001cab6527024`.
The full data reference is an oracle for checking these small examples.
It would defeat a production claim of private registration.

Use eight separate processes with the frozen task buckets, one independent
feedback simulator and an independent consumer. Verify the worker contributions
before solving. Compare the current combined model with its first-error
corrections, GPT alone after removal of Claude, and GPT after new visits to
the fixed feedback roster. A fourth model deliberately retains corrections
selected by the old policy. Score it only as an offline negative control
before removal. Deny its use after removal. Keep the frozen order of visits
and feedback rule even when the number of corrections changes.

Run the original Rust replay for the visited decision states on panel A.
Check each logit and the original published summaries when available.
Compare completion, unsafe proposals, approved writes, paired changes and
action trajectories. Record stale and mismatched rejections and transport
costs separately. No real account, external device, public service or
production unlearning claim is involved.
