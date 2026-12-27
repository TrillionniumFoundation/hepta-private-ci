# T5: raw and normalized recursive-credit comparison

This study follows the complete T4 result at `2c8e5af29ce057a37f27527e502de4d07b3196a3`. T4 unit propagation won all 24 raw-rate comparisons against the correct recursive gradient. T5 tests the resulting direction-versus-magnitude question on 24 new families; it does not change or replace T4.

Read `PROTOCOL.json` and `STEP_CONTROL.md` for the fixed primary endpoint, exact integer step gate, data order and scope. The copied `NDU_LEARNING_DERIVATION.md` supplies the underlying finite-model derivation; its T4 schedule is historical context. T5's schedule is exclusively the new protocol.

Four methods times two optimizer groups times 24 families produce 192 fits, 9,216 training-curve rows and 18,432 actual native scalar updates. Each fit uses 48 iterations, 12 training worlds and 32 later-generated assessment worlds. The fixed ELF and the model, native wrapper and fsynced journal are copied byte-for-byte from T4 v2. Selected rates are 1/16 for raw and 1/64 after aggregate-gradient L2 normalization. The two optimizer journals and native receipts stay separate.

`step_contract_checks.py` checks scalar sign/rate, actual normalized integer lengths, zero input, rejection before intent, immutable selected rates and a deliberately doubled-step negative control. Its 20 actual native calls are preparatory checks, not learning outcomes. Existing unchanged journal failure controls remain in the frozen T4 v2 evidence. `STEP_CONTRACT_CHECKS.json` records the actual results and sources.

`build_bundle.py` creates a source lock and standalone `cloud_entry_t5.py`. It rejects any later change to the locked inputs. Training and assessment must follow the source commit. The launcher checks every source member, starts a bounded child, and retains actual failure/partial outputs in `hepta_t5_artifacts.tar.gz`. A failed child makes the T5 launcher exit nonzero after retaining its artifact.

The preferred resource is HeptaRuntime Colab or Kaggle. A successful provider allocation is required; another task's runtime cannot be used. The declared outer execution timeout is 300 seconds; child CPU/wall limits are 220/240 seconds, memory 1 GiB and per-file output 32 MiB. A disclosed local fallback can run the same frozen source if the providers refuse allocation.

This is a finite known-model development experiment. Data custody is not independent, neither forward nor gradient computation is native, and no new Agentd acknowledgement or production adoption is claimed.
