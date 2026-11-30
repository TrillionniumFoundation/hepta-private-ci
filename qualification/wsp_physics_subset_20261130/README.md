# Fixed public weight patch replay

This experiment reproduces one prespecified mechanism from arXiv:2611.27079v1 using the author's complete public small checkpoint and the author's target-informed run2 edit_large replacement tensors. The edit is selected and every input hash is fixed before any model forward here.

The original author core.logits and OmniLearnedAdapter are used without source changes. We classify the first64 jets in each of the ten prepared2048-row class blocks:640 paired historical test jets, original versus edited weights, clean versus soft1e-3. This is80 batches of32,2560 jet evaluations,80 body and80 classifier module calls. There is no gradient, optimizer, generator, patch search or alternate candidate. A full original state snapshot is restored and hashed after the comparison.

## What this can establish

It measures the author's normalized perturbation response alongside absolute response, clean accuracy/NLL, worst class accuracy drop, clean spread and centered clean-logit drift on exactly this subset. Full raw210 logits are retained for every batch. All changed state tensors and changed trainable parameter words are counted from original and candidate bytes.

It does not reproduce the complete paper's132 context gates, generator preservation, agent rediscovery, or training cost comparison. These are historical test examples used in the author's selection, not a new holdout. The original agent was Claude Opus5.5; running its patch is not GPT discovering the circuit independently. Our CPU PyTorch2.6.0/NumPy2.2.6 profile does not assert bit equivalence with the author's CUDA environment. Original constructor arguments that cannot be inferred from checkpoint shapes are reported.

## Inputs and execution

The previously qualified stage1 range ZIP reader is reused byte-for-byte. It retrieves complete selected members using explicit HTTPS206 ranges, validates ZIP CRC plus whole-member SHA256, and never downloads the7.86GB or2.82GB archive in full. Complete clean and perturbed NPY members are each below128MiB. A200 response to a Range request fails before a body is accepted. The direct34,605,223-byte checkpoint is separately fully hashed. Its plain state dictionaries load through the original adapter under PyTorch's official TORCH_FORCE_WEIGHTS_ONLY_LOAD=1 override.

Only exact original author checkouts are installed, including the original Hatch-generated OmniLearned version module; no package or model stub is used. Minimal numerical dependencies are pinned, installed transitive versions recorded. Setup is a separately bounded600 CPU/600 wall seconds with per-command logs and waited CPU. Four new real process controls exercise completion, nonzero exit, SIGKILL prefix retention and rerun refusal.

The scientific child has900 CPU/1200 wall seconds, one CPU/thread,8GiB address space,128MiB per file,384MiB HTTP body and512 request ceilings. Each started/completed batch is fsynced. The owner retains exact partial logs and wait4 usage, kills its owned group at the deadline and checks cleanup. Missing final receipts never imply success. Every scientific output remains within a64MiB result cap; complete input model/data are not republished as artifacts.

The scientific branch is immutable after creation. Its workflow accepts only its first branch-creation push and run_attempt1, has no schedule or workflow_dispatch, and does not run on PR events or result-only branches. Any failure keeps its original identity and evidence; this implementation performs no automatic retry.

HeptaRuntime Colab/Kaggle remains the preferred route for private experiments. This independent public CPU replay uses CI while the official ROG compute controller is unavailable. No private checkpoint, credentials, host path or authentication material is part of this public job.

## References

- Paper: https://arxiv.org/abs/2611.27079
- Original code: https://github.com/rbonnetguerrini/WSP-mech-interp-for-model-editing-in-particle-physics/tree/197604775ca7bc7b2474cf38025679bc38486c8d
- Original model source: https://github.com/ViniciusMikuni/OmniLearned/tree/25fef9fe9e00d822efff80fae0d505a1bd8c0069
- Original public archive record: https://zenodo.org/records/24377675
- Restricted state loading: https://docs.pytorch.org/docs/stable/notes/serialization.html#environment-variables

Actual numerical outcome remains pending at this source freeze.
