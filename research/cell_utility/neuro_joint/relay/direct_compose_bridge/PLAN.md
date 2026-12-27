# Controlled two-sender synthetic relay across configured runtimes

Run only synthetic byte sequences between separate authorized runtime
aliases through the managed process connector. Keep the public archive
experiment on localhost. No remote listener, direct address lookup,
customer data, repository checkout, public simulation record, action
arguments, hardware inventory or account credentials. Use standalone
standard-library Python on standard input, with bytecode generation
disabled. Publish no host names, jobs, process identifiers or paths.

Run one sender on each of two configured Linux runtimes, then a third
runtime as receiver. Each sender generates three independent fixed
synthetic states of lengths 256, 1024 and 4096 bytes and frames each
both raw and with zlib level 6. The same logical groups use different
sender-specific synthetic bodies. A lossless base64 text envelope
relays the actual six frames per sender. The receiving interpreter
must decode and compare each to an independently generated expected
body. Its separate receipts return through the connector to a fresh
verification interpreter on each sender runtime. No files shared
among these processes. Include local parity tests first.

Record binary bytes, base64 bytes, request and response sizes at
the tool argument level, controller elapsed milliseconds per call and
per stage, remote process clocks for encoding and decoding, and total
confirmed payload throughput. Treat all process launch, connector and
log polling costs as management overhead. Do not infer peer-to-peer
throughput, device identity, independent hardware, or network speed.
If a remote process is unavailable, preserve that event and use an
alternate configured alias only when necessary. Never copy data
from another study into this relay.
