# One forward can preserve multiple complete policy decisions

Let all policies contain the same complete immutable native router `r`, and
let `b` be one immutable bound batch. Write `R(b)` for the batch-roster digest.
For policy `k`, let `G[k]` be the existing private decision constructor,
including that policy's candidate identities, schema/policy digest, margin,
abstention edge and selected edge. Ordinary independent evaluation returns

`D[k] = G[k](b, r(b), R(b))`.

The grouped method evaluates `u = r(b)` and `d = R(b)` once, then returns

`D_shared[k] = G[k](b, u, d)`.

Since the router evaluation and roster digest are deterministic and the
arguments are immutable, `D_shared[k] == D[k]` for every policy, including all
private decision fields. It is the same decision constructor with equal
arguments. Sharing an immutable output is not sharing one policy's authority:
each policy digest, candidate set, margin and selected edge remains its own.
The existing selected-child method must still validate its exact decision and
batch before evaluating its selected head.

Necessary implementation conditions are concrete:

- Validate a bounded nonempty group before any evaluation.
- Compare the complete immutable routers before evaluating one of them.
- Keep the output-to-decision helper private; accept no caller-supplied logits.
- Use the same batch and same private helper as independent evaluation.
- Construct one separate decision per policy and preserve existing selection
  binding checks and durable host ordering.

The implemented group bound is1..32. Different candidates, schemas or margins
are allowed across policies; a different router is not. Different candidate
heads are necessary for the four16+16+16+12 action banks in this experiment.

For four policies, one shared call replaces four router forwards and four
roster-hash computations. It still yields four independently bound decisions
and performs four selected-child evaluations. The sixty output classes are
unchanged. Logical feature-weight products fall from6,048 to4,725 per query:
4,284 selected-expert products plus one441-product router instead of four.
Native hashing, validation, equality comparison, allocation and I/O costs are
additional; a wall-time improvement is measured, not implied by that count.

The research follow-up compares complete journal hashes and every returned
score/action digest with the original independently evaluated policies. The
production package's separate tests cover group bounds, different routers,
per-policy margins/abstention and unchanged decision binding. This document is
an equivalence argument, not a claim that those tests or the experiment have
passed before their separately retained receipts exist.

Model quality and deployment choice are unaffected. A useful router still
needs suitable prediction targets, enough independent trajectory coverage and
a benefit over the direct pooled head. No additional model-quality or useful-
work reward claim follows from this execution optimization.
