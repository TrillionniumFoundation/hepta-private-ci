# Read-only diagnosis of the first causal input admission failure

The original request `ndu-neural-portfolio-causal-20261213-v1` failed input admission with `INPUT_REMOTE_MANIFEST_MISMATCH`. Its public receipt states that no GPU job was submitted and that the dataset upload effect still requires reconciliation. This is a transport/admission failure, not a neural experiment result.

## Confirmed facts

The deployed standard adapter was read without modification:

| File | SHA-256 |
| --- | --- |
| `private_dataset.py` | `7dfe75431341e257c21d6913d68dfb7ef2267e8a1214a6d24680857087b77227` |
| `kaggle_transport.py` | `54cf44baba15112b4cc6bc9b31d83bae2cbc1b9c0f7c4df0a5507368f04914e2` |
| `hepta_kaggle.py` | `a7c0f17d16f1f7cde6a8687998f1d471f1b5f20db35a5bb2905ef862e0efc3de` |
| Selected account launcher | `8eafc6f286b23cb63616d259dc62b16d6f076b70e115a007ed2148c4e022f870` |

The first three files belong to the deployed `batch-private-inputs-nbm-20261204-create-ref-v1` release. The launcher belongs to the matching `ordinary-account-private-inputs-nbm-20261204-create-ref-v1` release. Private host paths and account identifiers are omitted.

`private_dataset.py` collects the provider's `ListDatasetFiles` response into a dictionary from filename to byte count, then requires exact equality with the dictionary of original uploaded files. Any difference raises `INPUT_REMOTE_MANIFEST_MISMATCH`. It retains hashes and identity/ACL booleans, but the observed filename/size dictionary is neither included in the public receipt nor persisted by the failure event. The existing failure receipt alone therefore cannot reveal the exact mismatch.

Kaggle's official [Datasets documentation](https://www.kaggle.com/docs/datasets), in its upload processing and Archives sections, states that uploaded archives are expanded by the service and their directory structure is preserved so notebooks can read the contained files.

The deployed standard CLI exposes `input-prepare`, `input-advance`, and `input-observe` only under the router's account/request lease. It does not expose an independent filename-inventory command. Its generic JSON `call` interface is parsed back through that CLI contract. A diagnostic release scoped to another historical task cannot be repurposed by changing its scope.

## Inference and remaining uncertainty

Uploading `full_artifacts.zip` while expecting the remote inventory to retain that exact archive filename and compressed byte count is incompatible with the documented archive-expansion behavior. This is a concrete, source-supported explanation for the failure. We have not read this request's actual remote `seen` dictionary, so we do not claim to have directly observed its exact expanded file list or excluded every additional difference.

The already authorized next transport attempt uses the required original files individually, keeps each frozen source/checkpoint byte hash unchanged, and passes through the same strict private-input admission and mount verification. It is a separately identified input transport attempt; it must not silently rewrite the identity or evidence of the failed request. Successful exact manifest and mounted-byte checks remain necessary before starting the corrected experiment.

No credential file, router lease, gate, deployed code, or provider dataset was modified during this diagnosis. No training or repeated submission was initiated by this review.

## Subsequent authorized transport result

The runtime operator's separately identified request `ndu-neural-portfolio-causal-20261213-v2` uploaded the ten original files (1,270,024 bytes). Its admission-time public receipt reported `READY_FOR_MOUNT`, confirmed upload, no unknown remote effect, and a verified running notebook identity. The frozen refit/base source hashes remained `3dd126ff…` and `9ba7ff07…`. The replacement input manifest was `15d260fa76fb971c870d108584bb17a64766451ce2893aedbf564acae27677d4`.

This established that the normal individual-file route passed the unchanged remote manifest admission gate. At that admission stage, mounted-byte verification and computation were still pending; admission alone was not successful computation.

The subsequent v2 terminal receipt reported CUDA unavailable before training (zero neural runs). This is separately documented in `KAGGLE_ACCELERATOR_DIAGNOSIS.md`. Input manifest admission succeeded; v2 computation did not. Its expected mount attestation was not collected.
