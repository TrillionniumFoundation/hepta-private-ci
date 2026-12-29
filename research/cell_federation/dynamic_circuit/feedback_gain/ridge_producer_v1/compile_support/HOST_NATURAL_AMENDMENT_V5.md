# Native host launch amendment V5

The V3 compile invocation was never dispatched. Root's independent review found that its 604800-second host deadline could eventually terminate Rust, contrary to the required natural completion policy. The original V3 invocation and its bound plan remain unchanged as prospective, rejected startup artifacts; this is not a failed Cargo or model attempt.

The successor omits the host timeout field entirely. Its actual executable is `/bin/sh` with one fixed `-c` argument containing `exec` followed by the frozen Python entry and exact plan digest. There are no shell pipelines or background tasks. The shell is replaced in place, so the supervisor's actual child PID must equal the Python entry PID.

Before requesting any compiler child, the outer entry invokes the exact previously reviewed `host_natural_guard_v1.py` (3435 bytes, SHA256 d1832a3c09fe086c8970b0381480b0f452f74ae11d61b6d627e46e51ca19ee9f) from Git commit cff7548a33acfbac4f255dda75f599a20cf49f8a. That guard checks the actual runtime job environment, original request, original supervisor bytes (47411 bytes, SHA256 0af32c1592056e9e8eae1ad6b6a20e78dfd5d44fd22a35cc0fa53fedc736710f), operator/macOS execution, exact command/environment, absence of worker deadline selection, and actual same PID. The caller additionally requires the observed timeout value to be null. The complete request, supervisor source, child identity, and guard result are saved before the compiler request.

A guard refusal leaves the compiler-request counter false and is retained as an actual startup failure. It must not trigger an automatic retry, alternate supervisor, or a longer timeout. Explicit external cancellation, machine failure, and ordinary I/O failure remain possible; natural completion does not claim protection from them.

The old 600-second inner and 1800-second outer observations remain advisory natural-wait measurements. The exact execution helper records exceeded observations and continues waiting for the owned child; it sends no termination signal. No finite administrative host timeout is substituted for this behavior.

Only the outer entry, copied guard, and this startup specification change. The final plan binds the changed entry and the exact guard. All 264 native compiled input bytes, the 27-package locked dependency projection, numerical/source-recipe protocols, Cargo command, toolchain, and later 26-API bridge budget are unchanged. No prior control is replayed. The V5 plan points to the existing V3 prepared source manifest, whose original SHA remains 7c7d3065f8f485922bb92b699b6abd56b69d5dd2a55fda4e0749b8c260659727.

The actual launch is still held until root reviews this complete amendment and exact invocation. The planned no-timeout request is not evidence that the eventual host satisfies it; only the runtime guard's saved original request and PID observation can establish that for this single execution.
