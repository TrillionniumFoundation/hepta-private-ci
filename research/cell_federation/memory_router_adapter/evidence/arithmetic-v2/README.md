# Exact arithmetic continuation V2

The corrected, independently reviewed source e917c14174f0616cee50dbd508d8f24bb3e1e1d2
ran the original nine integer/rational cases once. Job
1a2bbc94069-49c7-5cb6 exited 0. A01 through A09 each have one attempted
and one completed entry. The complete report is 6729 bytes, SHA-256
7221790164b06030b79b4be6f360e0e87b0f6692e3bb17f4e24efc8d3b758949.

The earlier source 9287b18 attempt remains failed at JSON parsing, with
zero arithmetic cases attempted. It is retained in the original
arithmetic-first-attempt-v1 archive, included here byte-for-byte. A V2
success does not change the old exit code or invent its missing case ledger.

The only protocol representation change appends the two bytes 7d0a.
PROTOCOL_V2.json parses to the entire original prepared protocol object.
All nine inputs, thresholds and numerical functions stayed unchanged.
The old malformed protocol, old checker, original commands, source
before/after bindings, stderr and costs are retained. Static byte/AST
equivalence and the complete minimal correction diff are included.

## What the arithmetic established

- The existing H=4/H=2 budgets imply raw-logit limits 91021/136532 and
  sufficient integer head-column limits 22/33.
- Pending-relative 22 then 44, or 33 then 66, can evade a per-transition
  budget unless the complete active version remains the comparison anchor.
- An unchanged four-head artifact can have head-edit bound zero while
  changed queries move frozen drives from -1 to +1 and exceed that budget.
- Saturation and normalized-gap aliases can change content or representation
  without changing the ideal router function.
- Equal peer values can hide an ideal functional edit in a physical sample.
- The registered local second-coordinate coefficients are nondegenerate,
  and the maximum raw integer head bound stays inside signed 64-bit range.

A04/A05 were hand integer fixture expressions, not Rust model calls. A07
contained ten hand mixture-coordinate evaluations. A08 checked the registered
coefficient words and did not regenerate profiles. There were zero Memory,
Cell, HIA and native API calls, and no old trajectory replay.

The child process wall time was 36398958 ns, with user/system CPU about
0.027623/0.006905 seconds. The report's narrower arithmetic/final-hash scope
was wall 305042 ns and CPU 306000 ns. These scopes overlap and are not summed.
They establish no training-time advantage.

The actual Rust-backed builder, provenance-carrying owner, authority race
controls, natural-language trajectory input, and task utility still require
their own implementation and separately frozen execution plans. This
archive qualifies the bounded arithmetic/specification work only.
