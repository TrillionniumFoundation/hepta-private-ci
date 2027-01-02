"""Local-only fixed-byte Pythia loader; no downloads, installs or tokenization."""
import hashlib
import inspect
import time
from pathlib import Path

from .errors import digest, loads, need
from .pythia_indexed12_contract import (PROFILE_SHA256, blob_identity, bump, check_config,
    load_profile, package_snapshot, read_assets, software_metadata)


def strict_state_copy(model, checkpoint, torch, trace):
    """The sole approved legacy change is embed_out.weight -> lm_head.weight."""
    expected = model.state_dict()
    need(type(checkpoint) is dict and len(checkpoint) == len(expected) == 76,
         "FIELD_CHECKPOINT_ROSTER", "Checkpoint/state must contain 76 fields")
    missing, extra = set(expected) - set(checkpoint), set(checkpoint) - set(expected)
    if not missing and not extra:
        mapped = checkpoint
        mode = "identity"
    else:
        need(missing == {"lm_head.weight"} and extra == {"embed_out.weight"} and
             "lm_head.weight" not in checkpoint,
             "FIELD_CHECKPOINT_KEYS", "Only the unique legacy head rename is allowed")
        mapped = {("lm_head.weight" if k == "embed_out.weight" else k): v
                  for k, v in checkpoint.items()}
        mode = "unique_legacy_head_rename"
    for name, value in mapped.items():
        need(isinstance(value, torch.Tensor) and value.device.type == "cpu" and
             value.layout == torch.strided and value.dtype in (torch.float16, torch.float32) and
             tuple(value.shape) == tuple(expected[name].shape) and
             expected[name].dtype == torch.float32 and bool(torch.isfinite(value).all()),
             "FIELD_CHECKPOINT_TENSOR", "Checkpoint tensor shape/dtype/finiteness differs")
    trace["strict_load"] = {"mode": mode, "attempted": 1, "returned": 0, "validated": 0,
                           "tensor_values_modified_before_load": False}
    result = model.load_state_dict(mapped, strict=True)
    trace["strict_load"]["returned"] = 1
    need(not result.missing_keys and not result.unexpected_keys,
         "FIELD_CHECKPOINT_STRICT", "Strict load returned missing/extra keys")
    trace["strict_load"]["validated"] = 1


def official_source_identity(classes, profile, trace):
    aliases, sources = {}, {}
    for requested, cls in classes:
        path = Path(inspect.getfile(cls)).resolve()
        need(path.is_file() and 0 < path.stat().st_size <= (1 << 20),
             "FIELD_OFFICIAL_SOURCE", "Official source size exceeds cap")
        with path.open("rb") as stream:
            raw = stream.read((1 << 20) + 1)
            bump(trace["io"], "official_source_reads_returned")
            bump(trace["io"], "official_source_bytes_returned", len(raw))
        need(len(raw) <= (1 << 20), "FIELD_OFFICIAL_SOURCE", "Official source grew")
        resolved = cls.__module__ + "." + cls.__name__
        sha = hashlib.sha256(raw).hexdigest()
        sources[resolved] = sha
        aliases["transformers." + requested] = {"resolved_class": resolved, "source_sha256": sha}
    need(sources == profile["software"]["official_class_source_sha256"] and
         aliases == profile["software"]["requested_official_aliases"],
         "FIELD_OFFICIAL_SOURCE", "Official class source/alias differs")
    return {"official_class_source_sha256": sources, "requested_official_aliases": aliases}


def derive_head_table(head, candidate_bytes, profile, trace, store):
    """Byte-only splicing identities; no replacement tensor or forward is run."""
    from .native176_geometry import verify_stored_weights
    from .pythia_indexed12_engine import ROWS, raw_f32
    parent = raw_f32(head.weight)
    parent_info = {"bytes": len(parent), "sha256": hashlib.sha256(parent).hexdigest(),
                   "dtype": "float32", "shape": [50304, 128]}
    need(parent_info == profile["parent_state"]["lm_head.weight"],
         "INDEX_PARENT_HEAD", "Parent full-head bytes differ")
    parent_rows = b"".join(parent[row * 512:(row + 1) * 512] for row in ROWS)
    trace["stored_weight_identity"] = verify_stored_weights(candidate_bytes, parent_rows)
    table = {"0": parent_info}
    work = {"hash_attempted": 1, "hash_returned": 1, "bytes_submitted": len(parent),
            "new_weight_words_constructed": 0, "F32_RNE": 0, "head_forwards": 0}
    trace["head_identity_derivation_work"] = work
    for cell in range(12):
        hasher, cursor = hashlib.sha256(), 0
        work["hash_attempted"] += 1
        patch = candidate_bytes[cell * 1536:(cell + 1) * 1536]
        for position, row in enumerate(ROWS):
            offset = row * 512
            hasher.update(memoryview(parent)[cursor:offset])
            hasher.update(memoryview(patch)[position * 512:(position + 1) * 512])
            cursor = offset + 512
        hasher.update(memoryview(parent)[cursor:])
        work["bytes_submitted"] += len(parent)
        table[str(cell + 1)] = {**parent_info, "sha256": hasher.hexdigest()}
        work["hash_returned"] += 1
    need(all(table[k] == value for k, value in profile["historical_head_pins"].items()),
         "INDEX_HISTORICAL_HEAD_PIN", "Observed historical parent / route12 identity differs")
    record = {"schema": "hepta.weight.indexed12-derived-full-heads.v1",
              "generation": profile["generation"], "candidate": blob_identity(candidate_bytes),
              "parent_state_sha256": digest(profile["parent_state"]), "heads": table,
              "basis": "exact fixed-byte substitution in the verified parent, before any forward",
              "historically_observed_routes": [0, 12], "all13_executed_at_this_step": False}
    return table, store.put_json(record, "indexed12-derived-full-heads")


def load_pythia_indexed12(config, policy, store):
    return _load_pythia_indexed12(config, policy, store, held=False)


def _load_pythia_indexed12(config, policy, store, *, held=False):
    started = time.monotonic()
    trace = {"schema": "hepta.weight.pythia-indexed12-load.v1", "status": "entered", "io": {},
             "model_init_attempted": 0, "model_init_returned": 0,
             "checkpoint_decode_attempted": 0, "checkpoint_decode_returned": 0,
             "tokenizer_parse_attempted": 0, "tokenizer_parse_returned": 0,
             "tokenizer_encode_calls": 0, "model_forward_calls": 0,
             "downloads": 0, "installs": 0, "primary_error": None,
             "geometry_pack": {}, "candidate_constructions": 0, "candidate_RNE": 0}
    provider = router = None
    try:
        profile = load_profile(trace["io"])
        check_config(config, profile)
        need(store.max_artifact_bytes <= profile["budgets"]["max_artifact_bytes"] and
             store.max_total_bytes <= profile["budgets"]["max_artifacts_bytes"],
             "FIELD_ARTIFACT_CAP", "Session artifact limits exceed this fixed provider profile")
        before = package_snapshot(trace["io"])
        need(digest(before) == config["worker_package_sha256"],
             "FIELD_SOURCE_PIN", "Worker package is not the owner-admitted candidate")
        trace["source_before"] = before
        trace["software_metadata"] = software_metadata(profile)
        raw, paths = read_assets(config, profile, policy, trace["io"])
        trace["input_identities"] = {k: blob_identity(v) for k, v in raw.items()}
        from .native176_geometry import pack_geometry
        from .pythia_indexed12_hia import HeptaClosure, NativeIndexedRouter
        if held:
            from .pythia_held_router import PersistentIndexedRouter
            NativeIndexedRouter = PersistentIndexedRouter
        closure = HeptaClosure(config["hepta_root"], profile, policy, trace["io"])
        packed, pack_trace = pack_geometry(raw["geometry.bin"], profile["generation"],
                                           trace["geometry_pack"])
        need(blob_identity(packed) == profile["routing"]["packed_body"],
             "INDEX_ACTUAL_PACKED_BODY", "Packing differs from independently retained generation2 bytes")
        packed_ref = store.put_bytes(packed, "indexed12-packed-body",
                                     {"generation": profile["generation"],
                                      "source_geometry": trace["input_identities"]["geometry.bin"]})
        pack_ref = store.put_json(pack_trace, "indexed12-geometry-pack-proof")
        # This complete byte publication precedes every native/model forward.
        trace["packed_body"] = packed_ref
        trace["packing_evidence"] = pack_ref
        import numpy as np
        import torch
        from safetensors.torch import load
        from tokenizers import Tokenizer
        from transformers import GPTNeoXConfig, GPTNeoXForCausalLM, GPTNeoXTokenizerFast
        from .pythia_indexed12 import PythiaIndexed12Provider
        if held:
            from .pythia_indexed12_held import PythiaIndexed12HeldProvider
            PythiaIndexed12Provider = PythiaIndexed12HeldProvider
        need(torch.get_num_threads() == torch.get_num_interop_threads() == 1 and
             torch.get_default_dtype() == torch.float32 and
             torch.get_default_device().type == "cpu",
             "FIELD_CPU_CONTEXT", "Use one-thread CPU F32 worker context")
        torch.use_deterministic_algorithms(True)
        classes = (("GPTNeoXConfig", GPTNeoXConfig), ("GPTNeoXForCausalLM", GPTNeoXForCausalLM),
                   ("GPTNeoXTokenizerFast", GPTNeoXTokenizerFast))
        trace["official_sources"] = official_source_identity(classes, profile, trace)
        config_raw = loads(raw["config.json"])
        need(config_raw["tie_word_embeddings"] is False and config_raw["hidden_size"] == 128 and
             config_raw["vocab_size"] == 50304, "FIELD_MODEL_CONFIG", "Wrong model configuration")
        model_config = GPTNeoXConfig.from_dict(config_raw)
        model_config._attn_implementation = "eager"
        torch.manual_seed(0)
        trace["model_init_attempted"] += 1
        model = GPTNeoXForCausalLM(model_config).to(device="cpu", dtype=torch.float32)
        trace["model_init_returned"] += 1
        checkpoint_raw = raw["model.safetensors"]
        header_size = int.from_bytes(checkpoint_raw[:8], "little")
        need(2 <= header_size <= 65536 and 8 + header_size < len(checkpoint_raw),
             "FIELD_CHECKPOINT_HEADER", "Checkpoint header cap")
        loads(checkpoint_raw[8:8 + header_size])  # duplicate/nonfinite JSON rejection
        trace["checkpoint_decode_attempted"] += 1
        checkpoint = load(checkpoint_raw)  # exactly the bytes whose full SHA was checked
        trace["checkpoint_decode_returned"] += 1
        strict_state_copy(model, checkpoint, torch, trace)
        del checkpoint
        model.eval().requires_grad_(False)
        head, embedding = model.get_output_embeddings(), model.get_input_embeddings()
        need(head is model.lm_head and type(head) is torch.nn.Linear and
             head.bias is None and tuple(head.weight.shape) == (50304, 128) and
             head.weight.untyped_storage().data_ptr() != embedding.weight.untyped_storage().data_ptr() and
             [n for n, p in model.named_parameters(remove_duplicate=False) if p is head.weight] ==
             ["lm_head.weight"], "FIELD_UNTIED_HEAD", "An original untied head is required")
        trace["tokenizer_parse_attempted"] += 1
        tokenizer = Tokenizer.from_str(raw["tokenizer.json"].decode("utf-8"))
        tokenizer_config = loads(raw["tokenizer_config.json"])
        need(type(tokenizer_config) is dict, "FIELD_TOKENIZER", "Tokenizer configuration must be an object")
        token_count = tokenizer.get_vocab_size(with_added_tokens=True)
        need(type(token_count) is int and 1 <= token_count <= 50304 and
             tokenizer.id_to_token(0) is not None, "FIELD_TOKENIZER", "Unexpected fixed tokenizer vocabulary")
        trace["tokenizer_parse_returned"] += 1
        trace["tokenizer_token_count"] = token_count
        candidate = torch.from_numpy(np.frombuffer(
            raw["candidate_rows.bin"], dtype="<f4").reshape(12, 3, 128).copy())
        need(candidate.dtype == torch.float32 and bool(torch.isfinite(candidate).all()),
             "INDEX_PATCH_FINITE", "All fixed absolute patch words must be finite F32")
        head_table, head_ref = derive_head_table(head, raw["candidate_rows.bin"], profile, trace, store)
        trace["thirteen_derived_heads"] = head_ref
        router = NativeIndexedRouter(closure, raw["router.so"], packed, profile, store,
                                     packed_ref, pack_ref)
        identity = {"provider": ("pythia14m_indexed12_held_v1" if held else
                                "pythia14m_indexed12_v1"), "generation": profile["generation"],
                    "packed_body": blob_identity(packed), "head_table_sha256": digest(head_table),
                    "hepta_source_closure": profile["hepta_closure"],
                    "helper_mode": ("persistent_sequential_live_held_v1" if held else
                                    "complete_fixed_source_package_no_external_selector"),
                    "profile_sha256": PROFILE_SHA256, "assets": trace["input_identities"],
                    "parent_state_sha256": digest(profile["parent_state"]),
                    "software": profile["software"],
                    "worker_package_sha256": config["worker_package_sha256"],
                    "output_scope": profile["output_scope"], "tokenization_performed": False}
        provider = PythiaIndexed12Provider(model, model.gpt_neox, head, router, candidate,
                                         profile, identity, store, token_count, before, paths, head_table)
        need(provider.backend["worker_package_sha256"] == config["worker_package_sha256"],
             "FIELD_BACKEND_SOURCE", "Base Provider code identity differs")
        need(package_snapshot(trace["io"]) == before and load_profile(trace["io"]) == profile,
             "FIELD_SOURCE_CHANGED", "Source/profile changed during admission")
        trace["source_after"] = dict(before)
        # These are input identity rechecks, not a second checkpoint decode.
        _, checked_paths = read_assets(config, profile, policy, trace["io"])
        need(checked_paths == paths, "FIELD_INPUT_CHANGED", "Input paths changed")
        trace["parent_state_validation"] = {"all_76_fixed_fields_match": True,
            "fixed_parent_state_sha256": digest(profile["parent_state"]),
            "explicit_engine_work": dict(provider.engine.work),
            "inherited_TorchProvider_norm_and_hash_work_not_counted_as_engine_work": True}
        closure.check()
        trace["hepta_closure_after_matches"] = True
        trace["status"] = "admitted"
        trace["elapsed_seconds_before_receipt"] = time.monotonic() - started
        provider.admission = store.put_json(trace, "pythia-field-admission")
        return provider
    except BaseException as error:
        trace["primary_error"] = {"type": type(error).__name__, "code": getattr(error, "code", None)}
        trace["status"] = "failed"
        trace["elapsed_seconds_before_receipt"] = time.monotonic() - started
        try:
            store.put_json(trace, "pythia-field-admission-failed")
        except BaseException:
            pass  # The original admission failure remains the raised exception.
        if provider is not None:
            try:
                provider.close()
            except BaseException:
                pass
        elif held and router is not None:
            try:
                router.abort("loader_failed_before_provider", error)
            except BaseException:
                pass
        raise
