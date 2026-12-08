# Terminal VERIFY coalescing: independent runtime qualification

This candidate implements a narrowly defined change to the frozen sampled multimodal executor: when a legal VERIFY can only be followed by a forced STOP, its probability mass is transferred to STOP. The original d78 training and TEST source remains byte exact. No optimizer update, formal training case, or formal TEST case belongs to this qualification.

**Current status:** the five new Python modules have passed Ruff F, formatting, the repository's actual `just fmt` gate, and independent local AST comparison. The pure source/population checks have passed. The six Torch component tests and 288 actual paired requests have **not yet run**. Source review and actual runtime qualification are separate gates.

## Frozen identity

| Item | SHA256 |
| --- | --- |
| New source manifest | `71f5d9b03b5af8b39baea572e98f5ffc8a4ab22f00ad59e2ce3273569aee5628` |
| Inherited d78 manifest | `d78d883473beba7f40c20aaf62cef3aadf545094df0f68c4d4344a3a9cac4f09` |
| Canonical protocol payload | `ca131d587949e298b68f65c25ce235882f79549e709febeb4fb35b574494d52e` |
| PROTOCOL.json bytes | `cd8fa89e92ba4403b038faa25613adca201a1acee7ec80f40d94b37b831f1fe2` |
| Complete case population | `25208319dff3cb7bb8525f50e3cd459ea29f0f5661fbf343d6a55cf29de3e661` |
| Existing 44-model registry | `1e7e4a0dfaf341d1af66158d55c75f27d997b98ef2985e5b2a64dd4d45edffc8` |
| Prior actual nine-field runtime qualification | `32ddcbfdeb6d391d27eb2c7d383b86740eb08dbc3d254e02dce61bb9f089543f` |
| Prior fixed-schedule coupling result | `f8cdac16f5eaea5eded91685363c17da65b07d8b0650215f38254ba9fc855846` |

`source_v1/TERMINAL_POLICY_SOURCE_MANIFEST.json` declares 116 files; its own file makes 117. Exactly 111 inherited files, including the old `SOURCE_MANIFEST.json`, retain their original bytes. Only the five new modules are added. Runtime dependencies include CPU Torch, NumPy, and Pillow as used by the inherited code. The actual nine-field runtime is compared with the prior qualified profile; an unqualified replacement environment cannot be treated as equivalent.

The new files are in `experiments/multimodal_output_portfolio/joint_hepta_20261029/`:

- `terminal_coalescing_policy_v1.py` implements the predictable gate, probability pushforward, original-draw coupling, mapped greedy choice, and correctly represented log probabilities.
- `terminal_coalescing_runtime_v1.py` is an explicit new executor derived from the unchanged original runtime. Its trajectory and audit-close schemas are new. `EXPLICIT_RUNTIME_FORK.diff` records the complete textual difference.
- `terminal_coalescing_plan_v1.py` fixes the endpoint population, contexts, namespace, owned seeds, and qualification requirements.
- `test_terminal_coalescing_policy_v1.py` contains six component checks. These include support boundaries, probability conservation, a counterexample to mask-and-renormalize, owned RNG equality, mapped greedy behavior, and the distinction between latent and marginal scores.
- `qualify_terminal_coalescing_v1.py` restores pinned endpoints, executes both policies, verifies media/core/ledger identities, and retains full neural gradient witnesses.

## Decision rule and scope

Let `remaining` be service credits before the decision. The sufficient predictable gate is:

```text
not stopped
and not verify_fresh
and steps < horizon
and remaining >= 85
and (steps + 1 >= horizon or remaining - 30 < 80)
```

The constants are tied to the inherited legal-action and fee contract: VERIFY costs 30 credits, final STOP/delivery requires a 55-credit reserve, and the cheapest content action with that reserve needs 80. Under this gate, taking VERIFY leaves no subsequent content decision. The original suffix is an unqueried, RNG-free forced STOP.

The new profile accepts only `resource_observation="logical_zero"`. It measures and prices actual CPU/wall time, but the actor's clock features remain zero. Allowing measured clocks here would let extra checking/logging overhead alter the actor's state before any mapped VERIFY and invalidate the coupling argument. A separate measured-clock profile would require its own specification and qualification.

For an original action law `p`, the effective law is `q_STOP = p_STOP + p_VERIFY`, `q_VERIFY = 0`; every other probability is unchanged. Stochastic execution draws exactly once from the original law with its original owned generator, retains that latent action, then maps a dominated VERIFY to STOP. It does not mask VERIFY and renormalize. Greedy execution maps the original argmax and does not rerank the merged distribution. Forced STOP executes neither the policy head nor a policy RNG draw.

For a marginalized effective STOP, the correct score is the derivative of `logsumexp(log p_VERIFY, log p_STOP)`. For an explicitly retained latent action, the original latent score with the mapped payoff is a valid alternative representation. Substituting the original STOP score for an effective merged STOP is incorrect. The new executor does not claim that the inherited training replay supports its new schema; the old replay rejects that schema. A complete new training owner is outside this qualification.

For the admitted paired successful paths, the four delivered media, content/core state, observer utility, and all owned RNG endpoints must be identical. Exactly 30 service credits are saved if a terminal VERIFY is mapped; otherwise the service return is unchanged. Differences in physical time and full physical-cost return are measured and retained, with no physical-cost dominance claim. This qualification does not establish a general recursive-NDU theorem, a globally optimal portfolio, natural semantic quality, or an advantage over the independently selected strong fixed policy.

## Complete qualification population

All four initial endpoints and all eight media-CV trained endpoints are taken in the order of the already frozen 44-model registry. No endpoint is chosen using new TEST outcomes. The namespace is `hepta-terminal-coalescing-dynamic-20261208-456586-v1`. Owned seeds are fixed by context and strategy, shared across models, and never searched for a desired VERIFY event.

| Context | Initial credits | Horizon | Source |
| --- | ---: | ---: | ---: |
| Forced STOP | 65 | 3 | 0 |
| VERIFY unaffordable | 90 | 3 | 1 |
| Budget dominance | 115 | 3 | 2 |
| Horizon dominance | 190 | 1 | 3 |
| Budget and horizon | 115 | 1 | 4 |
| Open continuation | 190 | 3 | 5 |

The fixed total is 12 endpoints × 6 contexts × 2 strategies × 2 executors = **288 actual requests**, forming **144 pairs** and **1,152 actual media files**. The count of content/core transitions is observed from all actual actions; a fixed positive transition count is not promised. Every model/context/strategy cell, including zero natural mappings, remains in the report. Failed or partial runs retain their attempted/returned denominators and raw outputs; they are not retried or silently excluded.

Each pair independently validates the actual trajectory hash, four media hashes, complete core-trace descriptors, full cost ledger, immutable model/observer/source snapshots, and owned RNG boundaries. The policy RNG is reconstructed from the original logged categorical laws. Before the first mapped VERIFY, state/control/masks must agree. After a mapped VERIFY, the original must have only its forced STOP suffix. Physical settlement is validated independently in both executions.

## Twenty-four actual neural gradient witnesses

For the two fixed dominance contexts and all 12 endpoints, the runner reconstructs the live original encoder-to-actor computation and compares four correct derivatives with fixed action coefficients: latent expectation, effective expectation, effective-action score expectation, and latent-action score expectation. The comparison covers every trainable parameter as well as the actual feature and logit tensors, at absolute tolerance `2e-11` and relative tolerance `2e-10`. The encoder-to-actor gradient must be measured on this actual model path. This is an action-law identity with fixed coefficients, not a codec-return or complete rollout-gradient claim.

The incorrect original-STOP score is retained as a fifth form. Its wrong-minus-correct logit gradient is independently checked against `p_VERIFY * c_STOP * (e_STOP - e_VERIFY)`. All 24 fixed groups remain in the result. A difference above `1e-12` is reported as resolved coverage; an extremely small VERIFY probability may produce an unresolved contrast without invalidating the correct identities. The nondegenerate component check separately supplies a resolved counterexample. Neither model weights nor seeds are changed to increase coverage.

Each of the 24 raw tensor files stores all five forms' named parameter gradients, exact `None` entries, parameter shapes and `requires_grad` flags, and the feature/logit gradients. Frozen parameters remain explicit `None` entries and are distinguishable from trainable but unused parameters. Every packet is reopened with `weights_only=True`, tensor-hashed, and included in the complete artifact inventory. Gradients are not assigned to `.grad`; there is no optimizer step.

The existing architectures have 978,071 trainable parameter elements. A conservative uncompressed upper bound for the five full parameter-gradient forms is 938,948,160 bytes (about 895.45 MiB) across all 24 cases; actual unused parameters are stored as `None` and reduce this amount. Metadata, media, traces, and archive overhead are additional. Before execution, the operational wrapper must check enough free space for the raw outputs and their complete archive, and size transport chunks using actual bytes. It must not omit raw vectors to meet an artifact cap. A case is saved and released before the next case; all 24 remain on disk.

## Execution

Use the reviewed numeric runtime and launch with `-B` so source verification sees the exact sealed inventory. The existing registry directory must contain the pinned packets for the 12 selected endpoints; the input registry copy alone does not contain model weights. The registered model loader checks the packet identities and strictly restores the model. Prior qualification and fixed-coupling result JSONs are included under `inputs/`.

```bash
cd source_v1
PYTHONDONTWRITEBYTECODE=1 "$QUALIFIED_PYTHON" -B -m \
  experiments.multimodal_output_portfolio.joint_hepta_20261029.qualify_terminal_coalescing_v1 \
  --source-manifest TERMINAL_POLICY_SOURCE_MANIFEST.json \
  --source-sha256 71f5d9b03b5af8b39baea572e98f5ffc8a4ab22f00ad59e2ce3273569aee5628 \
  --registry "$EXISTING_MODELS44_ROOT/MODEL_REGISTRY.json" \
  --prior-qualification ../inputs/PRIOR_QUALIFICATION.json \
  --fixed-coupling-result ../inputs/FIXED_COUPLING_RESULT.json \
  --output "$NEW_QUALIFICATION_OUTPUT"
```

The output directory must be new. The runner creates `PLAN.json`, component-test logs, immutable import receipts, inputs, both actual episodes for every pair, per-pair checks, per-case gradient witnesses, `ALL_FILES.json`, and `RESULTS.json`. The operational dispatcher retains complete stdout/stderr, actual resource/runtime identity, and an independent full archive readback. A partial or failed result does not authorize promotion of this new execution profile.

## Review provenance

`FORMATTING_V1.json` records actual Ruff and repository formatting gates; `LOCAL_AST_REVIEW_V1.json` separately confirms unchanged ASTs. `PURE_POPULATION_PREFLIGHT.json` records the exact source count, all inherited hashes, complete deterministic population, and direct execution of the source verifier's pure functions, including JSON serialization of its manifest pin. None of these records is a Torch or neural qualification result. The earlier command-length transport failure is retained in `FORMATTING_TRANSPORT_HISTORY.json`; it occurred before Python executed and is not a failed scientific experiment.
