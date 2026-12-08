# Non-entropic recursive NDU: exact finite reference

This self-contained directory mirrors the minimal workspace paths so that both the candidate and the independently authored verifier are runnable. It is a new mathematical research profile, separate from every sealed neural study.

## Reproduce

Run with Python 3.10 or later, using only the standard library:

```sh
python portfolio_math/finite_recursive_ndu.py
python research/portfolio_control_v5/verify_recursive_ndu_reference.py
```

The candidate evaluates 80 complete Markov action tables and 20 distinct observable root history trees. The independent verifier imports no candidate kernel or solver; it reconstructs all 80 tables, 144 complete terminal outcomes, 3 Bellman nodes, 400 dual inequalities, and 5 caps. The deterministic optimum is 7/4, compared with 3/2 for the strongest no-query policy. All terminal actions deliver the declared text-and-image bundle and consume real hard-budget credits; QUERY is separately charged.

The positive-domain harmonic certainty equivalent H=(E[1/U])^-1 is non-entropic. Deterministic recursion reduces to the real-valued instant-plus-discount form of frozen main494689. No Rust FixedQ32 byte parity is claimed. The specification includes finite time consistency, explicit model/value error bounds, the correct full parameter derivative, a bounded-positive Brownian given-policy well-posedness argument, and exact counterexamples concerning information timing, arithmetic mixing, and sample plug-in bias.

The constrained result concerns one specifically declared root policy coin, evaluated by H of conditional policy utility. It is not a proof about all behavioral randomization timings. A small LP exists in inverse-recursive-utility coordinates for that limited class, not because the objective is an entropic terminal moment.

Neural requests, optimizer updates, and media emissions performed by this reference: zero. No neural efficacy, unknown-model calibration, general coupled FBSDE existence, or neural parameter global optimality is claimed. The separately authored root verifier has only source formatting changes (the AST is unchanged); its exact passing receipt and the original candidate result are byte-identical. The complete original eight-file snapshot is retained under `provenance/original_v1/`.

Frozen main source byte identities and fixed-commit links are in the specification and SOURCE_PINS.json; the repository itself is not duplicated here.

## Formatting provenance

This publication is version 2. The original snapshot manifest is `de5836b3b252c9357d83dd59642df0c184c2b26ce4a38b7f623fec7f77471f6d`. The original two Python files failed the initial format-only check; both passed Ruff F checks, were formatted in a separate directory, and retained exactly the same AST. The repository `just fmt` gate passed without unrelated changes.

| File | Original SHA256 | Formatted SHA256 |
| --- | --- | --- |
| Candidate | `681141ac378d14a82151e3394b87460f4517d53c46ae3709eb5b4bf1f703a0aa` | `894900216be9d86b20d4b6ba0b010d1d767ee77342710766530fb66748440634` |
| Independent verifier | `36189255ddf47488284950df650ee06277b985411173f7dbc2cbc4d2a0985946` | `8a65b4da9f8277be3c769285a9519ac707204b33ff8b2d6a2c9723ccbd30f3a6` |

The candidate and verifier were rerun in this self-contained layout. They reproduced the original result `0d7299f92b90d6a0f896bb1a34824ea7e03b99acb37142be9647bf2bf384e4f5` and review `e0aca312677d09d8e5b2e9121cab4d841ad5a9fd55c7c84af3e71a7c233b4d4f`. These are exact finite arithmetic checks, with zero neural requests or optimizer updates. See `formatting/REPRODUCTION_V2.json` for the actual commands and receipts.
