# Actual blocking CI for the composed Cell head

Head `3a001eaa79bdfc149d42afbd3120a327c80a1939`,
[blocking-ci run 47297137726](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/47297137726),
finished with failure. This directory retains all nine failed jobs' complete
decoded UTF-8 logs as deterministic gzip members, separately from the earlier
#7998 run. `API_OBSERVATIONS.json` includes exact uncompressed/compressed hashes,
sizes, observed image digests and the actual job/step conclusions.

All nine logs report HTTP 401 while the remote executor pulls a fixed OCI image.
The x86 and ARM lanes name two different pinned digests. No Rust diagnostic
error code was observed in these logs; that absence does not prove that all
targets will compile once the external execution environment is available.

The 375-test native Neuron package result is retained as its own scoped result,
not a replacement for this failed external matrix. This diagnosis changed no
image pin, credentials, runner permission, gate or retry policy and did not
rerun the matrix.
