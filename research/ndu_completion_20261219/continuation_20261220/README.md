# NDU generation continuation — 2026-12-20

The substantive current report is [REPORT_ZH.md](REPORT_ZH.md). It distinguishes
fixed-source inventory, executed diagnostics, new mathematical/reference work,
native functionality, and unclosed neural training/product integration.

| Component | Entry point |
|---|---|
| Full main/candidate tree and remote-head inventory | `REPOSITORY_INVENTORY.json`, three compressed TSV files |
| Original critic audit and actual profiled-intercept fit | [critic_semantic_audit_20261220](../generative_controller/critic_semantic_audit_20261220/README.md) |
| Participant-level risk and entropic-utility selection | [CALIBRATED_RISK_NDU_ZH.md](theory/CALIBRATED_RISK_NDU_ZH.md) |
| K-event recursive operator and full-tree derivatives | [multi_event/README.md](multi_event/README.md) |
| Signed Q16 bridge, 212 actual native calls, original v4 observation | [runtime/REPORT_ZH.md](runtime/REPORT_ZH.md) |
| Original production functions: actual CPU autograd qualification | [cpu_autograd_followup/README_ZH.md](cpu_autograd_followup/README_ZH.md) |
| Fixed-source main/candidate integration differences | [MAIN_INTEGRATION_ZH.md](runtime/MAIN_INTEGRATION_ZH.md) |
| Critic comparison figure and exact input identities | `figures/Critic_Moment_Repair.{png,svg,pdf}`, `figures/FIGURE_SOURCES.json` |

## Verify retained identities

From the repository root:

```bash
python -B research/ndu_completion_20261219/continuation_20261220/verify_delivery.py
```

The checker reads `DELIVERY_MANIFEST.json`, checks byte counts and SHA256,
parses new Python source, checks local Markdown links, decompresses the three
inventories, and checks component/result source bindings. It makes no model or
provider calls and does not repeat the numerical experiments. The separately
retained `DELIVERY_CHECK.json` is the actual read-only check result.

Each component documents its numerical reproduction command. Use new output
paths for experiments that reject overwriting originals. `ENVIRONMENT.json`
records the local Python/NumPy/SciPy/Matplotlib versions and formatter scope.
Generated CSV uses its original CRLF line endings; bytes are preserved rather
than rewritten after hashing. Code/doc whitespace checking recognizes CRLF.
Four retained CPU JSON observation receipts also preserve their original extra
terminal newline; the code/document whitespace gate excludes generated JSON.

The known finite-law, categorical, and HIA checks do not constitute new natural
multimodal performance results. The critic fit and participant export use
already revealed development data. Original v4 cloud effects and expenses
remain unknown until the same request can be reconciled.
