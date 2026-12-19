# Finite generation feedback protocol

The research binary `ndu-feedback-generation` reads bounded TSV requests on
stdin and writes one response per line. It owns the fixed-cost session budget
and execution handshake. It does not call a model, solve an NDU table, inspect
media, or grant inference authority.

`INIT`, `CHOOSE`, `REFINED`, and `EMITTED` retain their existing formats and
responses. The additive command is:

```text
CHOOSE_COMPLETION <session> <version> <depth> <portfolio> <latent_digest> <completion> <action> <value> <cost> [<action> <value> <cost>]
```

Separate every field with a tab. There must be exactly 10 or 13 fields,
including the command. `completion` is exactly `incomplete` or `emittable`.
Action triples use `emit` or `refine`, a finite value, and the session's fixed
cost. The five snapshot fields must match the session.

An incomplete state accepts only Refine, including a negative continuation
value. It rejects Emit. If the refinement depth or budget cannot reserve the
subsequent emission cost, it returns `ERR<TAB>NoFeasibleRefinement`. An
emittable state follows the existing Emit/Refine choice and requires an Emit
entry. Completion is a caller observation; future feasibility still belongs
to the solver/caller.

Success returns `OK<TAB>CHOOSE_COMPLETION` followed by session, new version,
remaining budget, depth, selected action, and value. Existing owner errors
retain their names without an added `Owner(...)` wrapper. Malformed requests
return `ERR<TAB>InvalidProtocol`. Rejected choices do not spend budget or
advance the snapshot.

A selected refinement must receive `REFINED` feedback before another choice;
emission must receive all four `EMITTED` output digests before sealing.
Requests remain limited to 4096 bytes, and EOF with an unfinished session
remains an error. These bindings do not authenticate the supplied content.
