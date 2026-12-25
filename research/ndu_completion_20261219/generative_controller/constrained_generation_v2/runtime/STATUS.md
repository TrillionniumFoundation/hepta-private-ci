# Collected successful request and observation chain

The terminal outcome is verified: 96 of 96 constrained outputs completed on
Tesla T4. All nine original artifacts and both provider logs were transferred
and byte-verified. Independent local token-byte reconstruction passed.
`EXECUTE_TERMINAL.json`, `COLLECT_TERMINAL.json` and
`ORIGINAL_VERIFICATION.json` retain exact evidence. The task-owned runtime
was released once after collection; no task-owned cloud job remains active.

The source and plan were externally retained before execution in GitHub commit
`ae4b632140444c8a02ca4961d26c43f1e2003511`. The immutable source SHA-256 is
`0084acc628556d629ff83a0bed58e982bd73103b8545124b832e630f035b6c3f`.

- Compute request: `ndu-constrained96-cbdf-20261219-v2`.
- Operator host: `rog`.
- Execute operator job: `1a291b25653-774e-b17a`.
- Provision key: `hc-77b56b1c132fe70cd6e14c0f35b9eb0c2a92861f`.
- Cloud job: `71ce0770-8b0c-4c67-94d7-e847ef5e5314`.
- Provider/account/accelerator: Colab, sunfo, T4.

The retained initial router observation confirms one allocation, one binding
and a cloud execution intent. No uncertain effect has been replayed. The plan
observed zero active runtimes on the chosen account before allocation.

While execution is active, observe that exact operator job and request.
A transport error is not a failed model call and does not authorize replay.
After a terminal result, collect the same request's original artifacts and
release its task-owned runtime. A successful operator exit is not sufficient:
the provider result and the actor's own original manifest must both be checked.

The observation chain above remains for incident analysis. The terminal
receipts supersede the initial running-phase observation.
