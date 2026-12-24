"""Freeze one public, bounded, actual backprop comparison before cloud launch."""
from pathlib import Path
import ast
import base64
import datetime
import gzip
import hashlib
import json

ROOT = Path(__file__).resolve().parent
def encoded(value):
    return (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()
def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

source = json.loads((ROOT.parent / "weightcode_source_manifest.json").read_bytes())
wsp = json.loads((ROOT.parent / "weightcode_scan_evidence/sparse_parameter_evidence.json").read_bytes())
audit = json.loads((ROOT / "ASSET_AUDIT.json").read_bytes())
assert source["commit"] == "297c24db4b63c09a78d3552ac5f90865eaf95c9a" and len(source["files"]) == 558
assert wsp["n_changed"] == 257 and audit["parameter_count"] == 803975
protocol = {
    "schema": "hepta-public-scan-actual-backprop-frozen-v1",
    "frozen_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
    "instance_id": "ncc5c260f", "condition": "addprim_jump", "source_commit": source["commit"],
    "source_manifest": pin((ROOT.parent / "weightcode_source_manifest.json").read_bytes()),
    "parent_params_sha256": wsp["base_params_sha256"],
    "published_wsp_child_params_sha256": wsp["child_params_sha256"],
    "published_wsp_sparse_values": pin((ROOT.parent / "weightcode_scan_evidence/sparse_parameter_evidence.json").read_bytes()),
    "experience_sha256": "9806cdd3425e394089f2083f147c6a3957e97e54fac2923dee346838f3504255",
    "historical_sealed_content_sha256": "32f4aea890601a2193db6b704c3475fe3408812b391f79a455f1e9a15d6c393a",
    "original_forward_sha256": "ea46799a4674ee314adccd652eb8417604347d4ec8fd4f4ca55ba70113a897f0",
    "HF_repository": "Boom5426/WeightCode", "HF_revision": "4c27541829737b8a4c438634d12792043409706d",
    "HF_manifest_sha256": "31edb7a83866bb9950e527a8f2d7d55826089a75552f1a34efa6a8247faba0e4",
    "SCAN_commit": "c4b756cbc010d75c912f16c42c8f15dc6b7e6c8f",
    "families": [
        {"name": "seq_grad_full", "official": True, "permitted_coordinates": 803975},
        {"name": "seq_grad_emb_head", "official": True, "permitted_coordinates": 3079},
        {"name": "seq_grad_new_row", "official": True, "permitted_coordinates": 128},
        {"name": "same257", "official": False, "permitted_coordinates": 257,
         "description": "Additional fixed gradient mask exactly matching the published WSP changed coordinates; support was known before this experiment"}],
    "learning_rates": [0.001, 0.01], "step_checkpoints": [10, 30, 100, 300], "run_seed": 0,
    "optimizer": {"name": "Adam", "betas": [0.9, 0.999], "eps": 1e-8, "weight_decay": 0.0,
                  "foreach": False, "full_batch_rows": 65, "precision": "float32", "loss": "mean CE at labelled OUT positions"},
    "fit_data": "Exactly one original jump row plus64 original old replay rows; no new labels, grammar supervision or pretraining",
    "selector": "Within each family include unchanged base and eight grid snapshots; minimize tuple(training CE, bitwise changed coordinate count, grid index); base index -1",
    "selection_rule_differs_from_original": "Original CLI chooses using V_check/old_check oracle score. This independent driver uses declared experience training CE only and does not construct any check/select/sealed arrays until all family selections are frozen.",
    "final_scoring": "Original NumPy forward.py and scan_readout_arrays, same historical sealed2568new+1000old. Cache base predictions; evaluate published WSP and four frozen winners. No subsequent selection or tuning.",
    "evaluation_batch": 256,
    "all_candidate_outputs": "Persist all32 full or sparse child-value artifacts, exact canonical identities, training CE, steps, LR, support size; final scoring limited to four preregistered selected winners plus fixed WSP and shared base",
    "planned_training_steps": 2400, "planned_candidate_snapshots": 32,
    "planned_complete_torch_forward_calls": 2435, "planned_complete_numpy_forward_calls": 92,
    "planned_complete_numpy_forward_rows": 21538,
    "provider": "colab", "accelerator": "T4", "colab_resource_profile": "public-ml-600s-work1g-art32m-v1",
    "computation_wall_seconds": 600, "end_to_end_wall_budget_seconds": 1200,
    "artifact_bytes_limit": 33554432, "CPU_library_threads": 1,
    "host_fallback_not_used_for_training": True,
    "public_inputs_only": True, "external_LLM_calls": 0,
    "metadata_compatibility": audit["archived_task_vs_current_builder"],
    "metadata_is_not_rewritten": True, "original_CLI_reproduction_claimed": False,
    "independent_driver": True,
    "information_budget_limitations": [
        "WSP's published program uses15195 model-probed rows and grammar knowledge; the BP fits use only65 labels. This is not a matched total-information or total-forward budget comparison.",
        "The WSP program exposed all1000 historical old test inputs and299/2568 new test inputs without using their test labels; the overall comparison is not strict unseen-input evaluation.",
        "The historical sealed set was already read in the reproduction and ablation audit; this is a fixed retrospective test, not a new prospective holdout.",
        "Published WSP's actual145.384second program time and212.464second full replay remain separate evidence. Reapplying its fixed257values here is not counted as a new zero-cost WSP discovery.",
        "One checkpoint and one seed provide no cross-model or multi-seed generalization estimate.",
        "The support-matched same257 baseline uses a support discovered by the published edit; it tests optimization on that support, not independent circuit localization.",
        "Training-CE selection differs from the paper's dev selector and can prefer overfitting. All candidate artifacts and selector decisions are retained for honest audit, not post-hoc cherry-picking."
    ],
    "failure_policy": "Single stable compute request; preserve partial artifacts, attempted/completed counters and actual receipts on errors. Unknown dispatch is reconciled under the same identity, never rotated into a duplicate run.",
}
frozen = encoded(protocol)
standalone = ("# Generated from an immutable public-source manifest; no credentials or private inputs.\n"
              + "FROZEN = " + repr(protocol) + "\n"
              + "SOURCE_MANIFEST = " + repr(source) + "\n"
              + "WSP_PATCH = " + repr(wsp) + "\n").encode() + (ROOT / "cloud_body.py").read_bytes()
ast.parse(standalone.decode())
assert len(standalone) <= 262144
for name, raw in (("FROZEN_PROTOCOL.json", frozen), ("run_public_scan_bp.py", standalone)):
    with (ROOT / name).open("xb") as output:
        output.write(raw)
receipt = {"protocol": pin(frozen), "source": pin(standalone), "syntax_checked": True,
           "training_started": False, "source_files_verified_at_cloud_start": 558,
           "generated_utc": protocol["frozen_utc"]}
with (ROOT / "FREEZE_RECEIPT.json").open("xb") as output:
    output.write(encoded(receipt))
print(json.dumps(receipt))
