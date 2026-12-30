"""Complete original ModelInfo inputs; no expected lookup is computed in Python."""
import copy
import hashlib
import json
from pathlib import Path
import random

MODEL_FIELDS = ["slug","display_name","description","default_reasoning_level","supported_reasoning_levels","shell_type","visibility","supported_in_api","priority","additional_speed_tiers","service_tiers","default_service_tier","availability_nux","upgrade","model_messages","include_skills_usage_instructions","include_plugin_usage_instructions","include_apps_usage_instructions","supports_reasoning_summary_parameter","default_reasoning_summary","support_verbosity","default_verbosity","apply_patch_tool_type","web_search_tool_type","truncation_policy","supports_image_detail_original","context_window","max_context_window","auto_compact_token_limit","comp_hash","effective_context_window_percent","experimental_supported_tools","input_modalities","used_fallback_model_metadata","supports_search_tool","use_responses_lite","node_repl_auto_review_required","node_repl_disabled","auto_review_model_override","model_specialty","tool_mode","multi_agent_version"]
U64_MAX = (1 << 64) - 1
I64_MIN = -(1 << 63)
I64_MAX = (1 << 63) - 1

def model(catalog, seed, slug, lean=True):
    raw = copy.deepcopy(catalog[seed % len(catalog)])
    defaults = dict(description=None, default_reasoning_level=None,
        additional_speed_tiers=[], service_tiers=[], default_service_tier=None,
        availability_nux=None, upgrade=None, model_messages=None,
        include_skills_usage_instructions=False, include_plugin_usage_instructions=False,
        include_apps_usage_instructions=True, supports_reasoning_summary_parameter=True,
        default_reasoning_summary="auto", support_verbosity=False, default_verbosity=None,
        apply_patch_tool_type=None, web_search_tool_type="text",
        supports_image_detail_original=False, context_window=None,
        max_context_window=None, auto_compact_token_limit=None, comp_hash=None,
        effective_context_window_percent=95, experimental_supported_tools=[],
        used_fallback_model_metadata=False, supports_search_tool=False,
        use_responses_lite=False, node_repl_auto_review_required=False,
        node_repl_disabled=False, auto_review_model_override=None,
        model_specialty=None, tool_mode=None, multi_agent_version=None)
    value = {key: raw[key] if key in raw else copy.deepcopy(defaults[key]) for key in MODEL_FIELDS}
    value.update(slug=slug, display_name=f"object-{seed}", description=f"field-{seed}-模型",
        priority=[-(1 << 31), -1, 0, 1, (1 << 31) - 1][seed % 5],
        used_fallback_model_metadata=bool(seed % 2),
        effective_context_window_percent=[I64_MIN, -1, 0, 95, 100, I64_MAX][seed % 6],
        comp_hash=None if seed % 3 == 0 else f"opaque-{seed}\x00",
        context_window=[None, I64_MIN, -1, 0, 1, I64_MAX][seed % 6],
        max_context_window=[None, 0, 1, 272000, I64_MAX][seed % 5],
        auto_compact_token_limit=[None, I64_MIN, -1, 0, I64_MAX][seed % 5])
    if lean:
        value.update(model_messages=None, description=None, additional_speed_tiers=[],
            service_tiers=[], supported_reasoning_levels=[], availability_nux=None,
            upgrade=None, experimental_supported_tools=[], input_modalities=["text"],
            default_service_tier=None, default_reasoning_level=None)
    assert set(value) == set(MODEL_FIELDS)
    return value

def config(seed=0):
    return dict(
        model_context_window=[None, I64_MIN, -1, 0, 1, 272001, I64_MAX][seed % 7],
        model_auto_compact_token_limit=[None, I64_MIN, 0, 1, I64_MAX][seed % 5],
        tool_output_token_limit=[None, 0, 1, 1 << 31, (1 << 63) - 1, 1 << 63, U64_MAX][seed % 7],
        base_instructions=[None, "", "exact override\n{{ personality }}\x00末尾"][seed % 3],
        personality_enabled=bool(seed % 2),
        personality=[None, "none", "friendly", "pragmatic"][seed % 4],
        model_catalog=None)

def cases(catalog):
    serial = 0
    def row(label, query, slugs, *, options=None, lean=True):
        nonlocal serial
        serial += 1
        candidates = [model(catalog, serial * 23 + i, slug, lean) for i, slug in enumerate(slugs)]
        cfg = config(serial) if options is None else copy.deepcopy(options)
        if serial % 13 == 0:
            cfg["model_catalog"] = {"models": copy.deepcopy(candidates[:2])}
            # Preserve candidate ModelInfo objects; catalog wire data needs an instruction source.
            for entry in cfg["model_catalog"]["models"]:
                messages = entry["model_messages"]
                if messages is None or messages.get("instructions_template") is None:
                    entry["base_instructions"] = ""
        return dict(id=f"{serial:05d}-{label}", query=query, candidates=candidates, config=cfg)

    fixed = [
        ("empty-both", "", []), ("empty-query-empty-slug", "", [""]),
        ("empty-query-nonempty", "", ["a"]),
        ("empty-slug-first", "team/gpt-5-extra", ["", "gpt-5"]),
        ("empty-slug-last", "team/gpt-5-extra", ["gpt-5", ""]),
        ("no-match", "absent", ["gpt-5", "gpt-4"]),
        ("exact", "gpt-5", ["gpt", "gpt-5"]),
        ("longest-reordered", "gpt-5-extra", ["gpt-5", "g", "gpt", "gpt-5-e"]),
        ("duplicate-first", "gpt-5-extra", ["gpt-5", "gpt-5", "gpt"]),
        ("direct-priority", "team/gpt-5-extra", ["gpt-5", "team/", "gpt-5-extra"]),
        ("direct-invalid-namespace", "bad space/gpt-5", ["bad ", "gpt-5"]),
        ("direct-extra-slash", "team/a/b", ["team/a", "a/b"]),
        ("suffix", "team/gpt-5-extra", ["gpt", "gpt-5"]),
        ("suffix-empty-namespace", "/gpt-5", ["gpt-5"]),
        ("suffix-extra-slash", "team/gpt/5", ["gpt"]),
        ("suffix-invalid-space", "bad name/gpt-5", ["gpt-5"]),
        ("suffix-invalid-dot", "team.example/gpt-5", ["gpt-5"]),
        ("suffix-nonascii-namespace", "团队/gpt-5", ["gpt-5"]),
        ("suffix-allowed-ascii", "A_z-09/模型-extra", ["模", "模型"]),
        ("nul-query", "x\x00y", ["x", "x\x00", "x\x00y"]),
        ("nul-namespace", "a\x00b/model", ["model"]),
        ("empty-suffix", "ns/", ["other"]),
        ("slash-candidate", "ns/a/b", ["ns/", "a/"]),
        ("case-sensitive", "GPT-5", ["gpt-5", "GPT"]),
        ("unicode-not-normalized", "e\u0301clair", ["é", "e", "e\u0301"]),
        ("unicode-composed", "éclair", ["e\u0301", "é"]),
        ("unicode-four-byte", "😀model", ["😀", "😀m"]),
        ("unicode-full-domain", "\x00\u007f\u0080\u07ff\u0800\uffff\U0010ffff", ["\x00", "\x00\u007f\u0080"]),
        ("fallback-personality-one", "gpt-5.2-codex", []),
        ("fallback-personality-two", "exp-codex-personality", [])]
    for label, query, slugs in fixed:
        yield row(label, query, slugs, lean=False)

    for character in "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-":
        yield row("ascii-namespace", character + "/target-more", ["tar", "target"])
        yield row("direct-before-namespace", character + "/target-more", ["target-more", character, character + "/"])
    for character in [" ", ".", ":", "@", "+", "!", "\t", "\r", "\n", "\x00", "é", "中", "😀", "\U0010ffff"]:
        yield row("unavailable-namespace", character + "/target", ["target"])
        yield row("unavailable-but-direct", character + "/target", ["target", character])

    for query in ["", "abc", "team/abc", "team/ab/c", "/abc", "é😀模型/abc", "ns/é😀模型", "x\x00y"]:
        prefixes = [query[:i] for i in range(len(query) + 1)]
        yield row("all-character-prefixes", query, prefixes)
        yield row("reverse-character-prefixes", query, list(reversed(prefixes)))
        for selected in prefixes:
            yield row("equal-slug-whole-object-tie", query, [selected, selected, "unrelated"])
            yield row("equal-slug-reversed-object-tie", query, ["unrelated", selected, selected])
    for width in [0, 1, 2, 7, 8, 15, 16, 31, 32, 63, 64, 127, 128, 255, 256, 511, 512, 1023, 1024, 4095, 4096]:
        query = "m" * width
        yield row("byte-length-boundary", query + "-tail", [query[:width // 2], query, query])
        yield row("suffix-byte-length-boundary", "owner/" + query + "-tail", [query, query + "-"])
    for seed in range(120):
        cfg = config(seed)
        yield row("complete-config-overrides", "selected-request", ["sel", "selected"], options=cfg, lean=False)
        yield row("fallback-config-overrides", ["unknown", "gpt-5.2-codex", "exp-codex-personality"][seed % 3], [], options=cfg, lean=False)
    for i, original in enumerate(catalog):
        for query in [original["slug"], original["slug"] + "-revision", "ns/" + original["slug"]]:
            item = row("complete-bundled-catalog-model", query, [], lean=False)
            fallback = model(catalog, i, original["slug"], False)
            candidate = {key: copy.deepcopy(original[key]) if key in original else fallback[key] for key in MODEL_FIELDS}
            candidate["used_fallback_model_metadata"] = bool(i % 2)
            item["candidates"] = [candidate]
            yield item
    rng = random.Random(0x550914)
    alphabet = ["a", "b", "c", "-", "_", "/", "0", "9", "é", "中", "😀", "\x00"]
    for i in range(512):
        query = "".join(rng.choice(alphabet) for _ in range(rng.randrange(0, 33)))
        slugs = ["".join(rng.choice(alphabet) for _ in range(rng.randrange(0, 17))) for _ in range(rng.randrange(0, 17))]
        if i % 3 == 0:
            slugs += [query[:rng.randrange(len(query) + 1)]]
        if i % 5 == 0 and slugs:
            slugs += [slugs[-1]]
        if i % 7 == 0:
            query = "owner_09/" + query.replace("/", "-")
        yield row("deterministic-complete-objects", query, slugs)
    long_ascii = "m" * ((1 << 20) + 1)
    yield row("over-one-mib-query-and-slug", long_ascii + "z", [long_ascii])
    yield row("over-one-mib-namespace-suffix", "owner/" + long_ascii, [long_ascii])
    long_unicode = "模" * 350000
    yield row("over-one-mib-canonical-utf8", long_unicode + "尾", [long_unicode])
    wide = [f"item-{i:05d}-" + "q" * 117 for i in range(8192)]
    yield row("over-one-mib-ordered-list-miss", "absent", wide)
    wide[-1] = "winner"
    yield row("over-one-mib-last-index", "winner-tail", wide)

def write(path, catalog_path):
    catalog_bytes = Path(catalog_path).read_bytes()
    catalog = json.loads(catalog_bytes)["models"]
    assert catalog and all(isinstance(row["slug"], str) for row in catalog)
    digest = hashlib.sha256()
    records = total_bytes = maximum_line = maximum_frame = candidates = over_cap = 0
    seen = set()
    with Path(path).open("xb") as output:
        for row in cases(catalog):
            assert row["id"] not in seen
            seen.add(row["id"])
            assert set(row) == {"id", "query", "candidates", "config"}
            frame_bytes = 32 + len(row["query"].encode("utf-8"))
            for candidate in row["candidates"]:
                assert set(candidate) == set(MODEL_FIELDS)
                frame_bytes += 8 + len(candidate["slug"].encode("utf-8"))
            case_catalog = row["config"]["model_catalog"]
            if case_catalog is not None:
                for entry in case_catalog["models"]:
                    messages = entry["model_messages"]
                    assert isinstance(entry.get("base_instructions"), str) or (
                        isinstance(messages, dict) and isinstance(messages.get("instructions_template"), str))
            data = (json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8")
            output.write(data)
            digest.update(data)
            records += 1
            total_bytes += len(data)
            maximum_line = max(maximum_line, len(data))
            maximum_frame = max(maximum_frame, frame_bytes)
            candidates += len(row["candidates"])
            over_cap += int(frame_bytes > 1 << 20)
    assert records > 1000 and over_cap >= 5 and maximum_frame > 1 << 20
    return dict(schema="codex.hia.model-metadata-lookup-whole-input.v1",
        cases=records, candidate_objects=candidates, bytes=total_bytes,
        sha256=digest.hexdigest(), largest_case_bytes=maximum_line,
        largest_source_frame_bytes=maximum_frame, frames_over_one_mib=over_cap,
        model_info_field_count=len(MODEL_FIELDS), config_field_count=7,
        catalog_bytes=len(catalog_bytes), catalog_sha256=hashlib.sha256(catalog_bytes).hexdigest(),
        expected_results_embedded=False, selection_semantics_computed_by_python=False,
        all_candidates_complete_typed_objects=True)
