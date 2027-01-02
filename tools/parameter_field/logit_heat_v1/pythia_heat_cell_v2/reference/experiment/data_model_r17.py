"""R17 pinned public data and native observations; no work at import time.

The R16 article parser and little-endian int64 token hashing are preserved.
There is no holdout selector. Hashes bind bytes, not independence or chronology.
Only native_anchors makes complete model forwards; observe_fit uses the frozen
backbone plus selected-position head calls. Hook counts distinguish both paths.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import re
import time
import urllib.parse
import urllib.request
import numpy as np

HEAD_SHAPE = (50304, 128)
POSITIONS = (63, 127)
MODEL_MAX_BYTES = 80 * 1024 * 1024


class DataModelError(RuntimeError):
    def __init__(self, message, receipt=None):
        super().__init__(message)
        self.receipt = {} if receipt is None else receipt


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def sha(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def file_identity(path):
    path = Path(path)
    if path.is_symlink() or not path.is_file():
        raise DataModelError("input is not a regular non-symlink file: " + path.name)
    a = path.stat()
    value = sha(path)
    b = path.stat()
    if (a.st_dev, a.st_ino, a.st_size, a.st_mtime_ns, a.st_ctime_ns) != (
            b.st_dev, b.st_ino, b.st_size, b.st_mtime_ns, b.st_ctime_ns):
        raise DataModelError("file changed during identity verification: " + path.name)
    return {"file": path.name, "bytes": b.st_size, "sha256": value}


def _sha(value):
    if not isinstance(value, str) or re.fullmatch(r"[0-9a-f]{64}", value) is None:
        raise DataModelError("invalid SHA256 identity")
    return value


def _integer(value, name, minimum=0):
    if isinstance(value, bool) or not isinstance(value, (int, np.integer)) or int(value) < minimum:
        raise DataModelError("invalid integer: " + name)
    return int(value)


def checked_file(path, expected_sha256, maximum_bytes=None):
    _sha(expected_sha256)
    result = file_identity(path)
    if maximum_bytes is not None and result["bytes"] > _integer(maximum_bytes, "maximum_bytes", 1):
        raise DataModelError("cached public input exceeds frozen byte bound", result)
    if result["sha256"] != expected_sha256:
        raise DataModelError("pinned public file identity mismatch: " + Path(path).name, result)
    return result


def load_bound_json(path, expected_sha256):
    checked_file(path, expected_sha256)
    raw = Path(path).read_bytes()
    if digest(raw) != expected_sha256:
        raise DataModelError("JSON changed between identity verification and read")
    def unique(items):
        result = {}
        for key, value in items:
            if key in result:
                raise DataModelError("duplicate JSON key: " + key)
            result[key] = value
        return result
    def nonfinite(value):
        raise DataModelError("nonfinite JSON number: " + value)
    return json.loads(raw.decode("utf-8"), object_pairs_hook=unique, parse_constant=nonfinite)


def fetch_pinned(url, path, maximum_bytes, expected_sha256, event_sink=None):
    """One pinned URL, no retry/fallback/overwrite; failed partial files remain."""
    path = Path(path)
    maximum_bytes = _integer(maximum_bytes, "maximum_bytes", 1)
    _sha(expected_sha256)
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme != "https" or parsed.hostname != "huggingface.co" or parsed.username or parsed.password:
        raise DataModelError("expected pinned public HTTPS huggingface.co URL")
    receipt = {"event": "public_input", "url": url, "path": str(path),
        "expected_sha256": expected_sha256, "maximum_bytes": maximum_bytes, "status": "started"}
    wall, temporary = time.perf_counter(), None
    if event_sink is not None:
        event_sink(dict(receipt))
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists() or path.is_symlink():
            receipt.update(checked_file(path, expected_sha256, maximum_bytes), cached=True)
        else:
            temporary = path.with_name(path.name + ".partial." + str(os.getpid()) + "." + str(time.time_ns()))
            receipt["partial_path"] = str(temporary)
            count = 0
            with urllib.request.urlopen(url, timeout=60) as source, temporary.open("xb") as out:
                for block in iter(lambda: source.read(65536), b""):
                    count += len(block)
                    out.write(block)
                    if count > maximum_bytes:
                        raise DataModelError("public source exceeds frozen byte bound")
                out.flush()
                os.fsync(out.fileno())
            identity = checked_file(temporary, expected_sha256, maximum_bytes)
            os.link(temporary, path)  # Atomic create; do not replace a racing cache.
            temporary.unlink()
            receipt.update(identity, file=path.name, cached=False)
            receipt.pop("partial_path", None)
        receipt.update(status="completed", wall_seconds=time.perf_counter() - wall)
        if event_sink is not None:
            event_sink(dict(receipt))
        return receipt
    except BaseException as exc:
        receipt.update(status="failed", error=type(exc).__name__, message=str(exc), wall_seconds=time.perf_counter() - wall)
        if temporary is not None and temporary.is_file():
            receipt["retained_partial"] = file_identity(temporary)
        if event_sink is not None:
            event_sink(dict(receipt))
        raise DataModelError("pinned acquisition failed: " + path.name, receipt) from exc


def acquire_public_inputs(workdir, protocol, event_sink=None):
    """Return paths and file identities without reading any dataset rows."""
    root = Path(workdir)
    model_dir, dataset_dir = root / "public_model", root / "public_data"
    spec, data = protocol["model"], protocol["dataset"]
    identities = {"model": {}}
    for name, expected in sorted(spec["files"].items()):
        if not isinstance(name, str) or Path(name).name != name or name in ("", ".", ".."):
            raise DataModelError("model file requires a plain basename")
        identities["model"][name] = fetch_pinned(spec["base_url"].rstrip("/") + "/" + name,
            model_dir / name, spec.get("maximum_file_bytes", MODEL_MAX_BYTES), expected, event_sink)
    name = data["filename"]
    if not isinstance(name, str) or Path(name).name != name or name in ("", ".", ".."):
        raise DataModelError("dataset file requires a plain basename")
    dataset_path = dataset_dir / name
    identities["dataset"] = fetch_pinned(data["url"], dataset_path, data["maximum_bytes"], data["sha256"], event_sink)
    return {"model_dir": str(model_dir), "dataset_path": str(dataset_path), "identities": identities}


def articles(path):
    """Unchanged R16 top-level WikiText article grouping rule."""
    import pyarrow.parquet as parquet
    rows = parquet.read_table(path, columns=["text"])["text"].to_pylist()
    groups, current = [], []
    for row in rows:
        if re.fullmatch(r"\s*= [^=\n].* =\s*", row):
            if current:
                groups.append("".join(current))
            current = [row]
        elif current:
            current.append(row)
    if current:
        groups.append("".join(current))
    return groups


def _tokens(value, name, length=None):
    array = np.asarray(value)
    if array.ndim != 1 or array.dtype.kind not in "iu":
        raise DataModelError("token IDs require one-dimensional integer sequence: " + name)
    if length is not None and len(array) != length:
        raise DataModelError("wrong token count: " + name)
    if not len(array) or np.any(array < 0) or np.any(array >= HEAD_SHAPE[0]):
        raise DataModelError("token ID outside frozen vocabulary: " + name)
    return np.asarray(array, dtype="<i8")


def tokens_sha256(value):
    return digest(_tokens(value, "token digest").tobytes())


def select_fit_articles(texts, tokenizer, protocol, exclusions):
    """Frozen fit permutation: prior exclusions skip, panel duplicates fail.

    The caller checks original exclusion JSON bytes against source_inputs.
    No holdout population is formed or sampled by this function.
    """
    fit = protocol["fit"]
    count = _integer(fit["articles"], "fit articles", 1)
    seed = _integer(fit["seed"], "fit seed")
    if (count != 128 or fit["hidden_positions"] != list(POSITIONS)
            or fit["label_positions"] != [64, 128] or protocol["dataset"]["split"] != "train"):
        raise DataModelError("unexpected frozen R17 fit layout")
    if (exclusions.get("schema") != "hepta.pft.r17.exposure-exclusions.v1"
            or exclusions.get("source_commit") != protocol["parent_research_commit"]):
        raise DataModelError("unexpected prior exposure schema/commit")
    raw_indices = exclusions["indices_by_split"]["train"]
    indices = {_integer(x, "prior train index") for x in raw_indices}
    raw_articles, raw_prefixes = exclusions["article_sha256"], exclusions["prefix64_sha256"]
    article_hashes, prefix_hashes = {_sha(x) for x in raw_articles}, {_sha(x) for x in raw_prefixes}
    if (len(raw_indices) != len(indices) or len(indices) != 49
            or len(raw_articles) != len(article_hashes) or len(article_hashes) != 153
            or len(raw_prefixes) != len(prefix_hashes) or len(prefix_hashes) != 153):
        raise DataModelError("prior exposure counts differ from frozen 49/153/153")
    receipt = {"schema": "hepta.pft.r17.fit-selection.v1", "seed": seed,
        "article_count": len(texts), "requested_articles": count,
        "prior_train_indices": len(indices), "prior_article_hashes": len(article_hashes),
        "prior_prefix64_hashes": len(prefix_hashes), "tokenizer_calls": 0,
        "tokenizer_output_tokens": 0, "selected": [], "trace": [],
        "holdout_selected": False, "status": "started"}
    selected, seen_articles, seen_prefixes = [], set(), set()
    try:
        for position, raw_index in enumerate(np.random.default_rng(seed).permutation(len(texts))):
            index = int(raw_index)
            trace = {"permutation_position": position, "article_index": index}
            receipt["trace"].append(trace)
            if index in indices:
                trace["outcome"] = "prior_train_index_excluded"
                continue
            article_hash = digest(texts[index].encode("utf-8"))
            trace["article_sha256"] = article_hash
            if article_hash in article_hashes:
                trace["outcome"] = "prior_article_content_excluded"
                continue
            raw_tokens = tokenizer.encode(texts[index]).ids
            receipt["tokenizer_calls"] += 1
            receipt["tokenizer_output_tokens"] += len(raw_tokens)
            trace["token_count"] = len(raw_tokens)
            if len(raw_tokens) < 129:
                trace["outcome"] = "shorter_than_129"
                continue
            tokens = _tokens(raw_tokens[:129], "fit article", 129)
            prefix_hash = tokens_sha256(tokens[:64])
            trace["prefix64_sha256"] = prefix_hash
            if prefix_hash in prefix_hashes:
                trace["outcome"] = "prior_prefix64_excluded"
                continue
            if article_hash in seen_articles or prefix_hash in seen_prefixes:
                trace["outcome"] = "duplicate_fit_panel_identity_failure"
                raise DataModelError("duplicate fit panel article/prefix; no replacement permitted")
            item = {"task": len(selected), "article_index": index, "article_sha256": article_hash,
                "prefix64_sha256": prefix_hash, "prefix128_sha256": tokens_sha256(tokens[:128]),
                "tokens129_sha256": tokens_sha256(tokens), "token_count": len(raw_tokens),
                "permutation_position": position, "tokens": tokens.tolist()}
            selected.append(item)
            receipt["selected"].append({k: v for k, v in item.items() if k != "tokens"})
            seen_articles.add(article_hash)
            seen_prefixes.add(prefix_hash)
            trace.update(outcome="selected", task=item["task"])
            if len(selected) == count:
                receipt.update(status="completed", selected_articles=len(selected))
                return selected, receipt
        raise DataModelError("insufficient eligible articles for frozen fit count; no redraw")
    except BaseException as exc:
        receipt.update(status="failed", error=type(exc).__name__, message=str(exc), selected_articles=len(selected))
        raise DataModelError("frozen fit selection failed", receipt) from exc


def regenerate_anchor_tokens(texts, tokenizer, recipe):
    """Return (padded32, prompt64, solution8, receipt), after checking every pin.

    padded32 is int64 (32,128), with -1 after each even row's 64-token prefix.
    The caller verifies exact dataset, tokenizer and recipe file identities.
    This function checks all listed article/token content before returning.
    """
    if recipe.get("schema") != "hepta.pft.r17.public-anchor-recipe.v1" or len(recipe["protection"]) != 16:
        raise DataModelError("unexpected public anchor recipe")
    padded = np.full((32, 128), -1, dtype="<i8")
    receipt = {"schema": "hepta.pft.r17.public-anchor-reconstruction.v1", "tokenizer_calls": 0,
        "tokenizer_output_tokens": 0, "protection": [], "status": "started", "model_forward_calls": 0}

    def reconstruct(item, minimum):
        index = _integer(item["article_index"], "anchor article index")
        if index >= len(texts):
            raise DataModelError("anchor article index outside parsed corpus")
        actual_article = digest(texts[index].encode("utf-8"))
        if actual_article != _sha(item["article_sha256"]):
            raise DataModelError("anchor article content pin differs")
        encoded = tokenizer.encode(texts[index]).ids
        receipt["tokenizer_calls"] += 1
        receipt["tokenizer_output_tokens"] += len(encoded)
        if len(encoded) < minimum:
            raise DataModelError("anchor article has too few tokens")
        return index, actual_article, _tokens(encoded[:minimum], "public anchor", minimum)

    try:
        seen = set()
        for j, item in enumerate(recipe["protection"]):
            index, article_hash, tokens = reconstruct(item, 128)
            if index in seen:
                raise DataModelError("duplicate protection recipe article index")
            seen.add(index)
            p64, p128 = tokens_sha256(tokens[:64]), tokens_sha256(tokens)
            if p64 != _sha(item["prefix64_sha256"]) or p128 != _sha(item["prefix128_sha256"]):
                raise DataModelError("public protection token pin differs")
            padded[2 * j, :64], padded[2 * j + 1] = tokens[:64], tokens
            receipt["protection"].append({"article_index": index, "article_sha256": article_hash,
                "prefix64_sha256": p64, "prefix128_sha256": p128, "rows": [2 * j, 2 * j + 1]})
        target = recipe["target"]
        if target["prompt_tokens"] != 64 or target["solution_token_slice"] != [64, 72]:
            raise DataModelError("target recipe must contain original 64/8 layout")
        index, article_hash, tokens = reconstruct(target, 72)
        prompt, solution = tokens[:64].copy(), tokens[64:72].copy()
        actual = {"prefix64_sha256": tokens_sha256(prompt), "prefix72_sha256": tokens_sha256(tokens),
                  "solution8_sha256": tokens_sha256(solution)}
        if any(actual[key] != _sha(target[key]) for key in actual):
            raise DataModelError("public target token pin differs")
        receipt["target"] = {"article_index": index, "article_sha256": article_hash, **actual}
        receipt.update(status="completed", padded32_raw_sha256=digest(padded.tobytes()),
            prompt64_raw_sha256=tokens_sha256(prompt), solution8_raw_sha256=tokens_sha256(solution))
        return padded, prompt, solution, receipt
    except BaseException as exc:
        receipt.update(status="failed", error=type(exc).__name__, message=str(exc))
        raise DataModelError("public anchor reconstruction failed", receipt) from exc


class FrozenNativeModel:
    """Pinned F32 CPU/eager/untied model in one isolated process.

    No fetching occurs here. event_sink(record) can persist each call receipt.
    parent_head returns a copy. Caller restores Parent in finally, then close().
    Direct output_head calls are permitted and counted as head_only calls.
    """

    def __init__(self, directory, protocol, event_sink=None):
        import torch
        from tokenizers import Tokenizer
        from transformers import AutoModelForCausalLM
        self.torch, self.protocol, self.event_sink = torch, protocol, event_sink
        self.events, self.hooks, self.partial_native, self.partial_articles = [], [], None, None
        self._active, self._head_only = None, None
        self.counts = {"full_model_invocations": 0, "full_model_calls": 0,
            "backbone_invocations": 0, "backbone_calls": 0, "backbone_input_tokens": 0,
            "head_module_invocations": 0, "head_module_calls": 0, "head_module_rows": 0,
            "manual_batch_invocations": 0, "manual_batch_calls": 0,
            "head_only_invocations": 0, "head_only_calls": 0,
            "head_copy_attempts": 0, "head_parameter_copies": 0, "backward_calls": 0}
        spec, runtime = protocol["model"], protocol["runtime"]
        if (spec["dtype"] != "float32" or spec["device"] != "cpu" or spec["attention"] != "eager"
                or runtime["cpu_threads"] != 2 or runtime["interop_threads"] != 1):
            raise DataModelError("unexpected frozen model or thread contract")
        root = Path(directory)
        self.identities = {name: checked_file(root / name, pin, spec.get("maximum_file_bytes", MODEL_MAX_BYTES))
                           for name, pin in spec["files"].items()}
        for key in ("HF_HUB_OFFLINE", "HF_DATASETS_OFFLINE", "TRANSFORMERS_OFFLINE", "HF_HUB_DISABLE_TELEMETRY"):
            os.environ[key] = "1"
        torch.set_num_threads(2)
        if torch.get_num_interop_threads() != 1:
            torch.set_num_interop_threads(1)
        if torch.get_num_threads() != 2 or torch.get_num_interop_threads() != 1:
            raise DataModelError("torch thread settings differ from frozen contract")
        torch.set_float32_matmul_precision("highest")
        self.model = AutoModelForCausalLM.from_pretrained(root, local_files_only=True,
            trust_remote_code=False, use_safetensors=True, dtype=torch.float32,
            attn_implementation="eager").eval()
        self.model.requires_grad_(False)
        self.output_head = self.model.get_output_embeddings()
        head = self.output_head
        if (head is None or tuple(head.weight.shape) != HEAD_SHAPE or getattr(head, "bias", None) is not None
                or head.weight is self.model.get_input_embeddings().weight
                or self.model.config._attn_implementation != "eager"):
            raise DataModelError("loaded model differs from frozen eager/untied Pythia head")
        if any(p.dtype != torch.float32 or p.device.type != "cpu" or p.requires_grad for p in self.model.parameters()):
            raise DataModelError("model parameters violate CPU/F32/no-gradient contract")
        names = [name for name, value in self.model.named_parameters() if value is head.weight]
        if len(names) != 1:
            raise DataModelError("output-head parameter name is ambiguous")
        self.head_parameter_name = names[0]
        self.tokenizer = Tokenizer.from_file(str(root / "tokenizer.json"))
        self._parent_head = head.weight.detach().cpu().contiguous().numpy().copy()
        self.parent_head_sha256 = digest(self._parent_head.tobytes())
        self.before = self.state_digest()
        self.backbone_before = self.state_digest(exclude=(self.head_parameter_name,))
        for key, actual in (("parent_f32_state_sha256", self.before), ("parent_f32_head_sha256", self.parent_head_sha256)):
            if key in spec and actual != spec[key]:
                raise DataModelError("loaded Parent identity differs: " + key)
        self._installed_head_sha256 = self.parent_head_sha256
        self._install_hooks()
        self._event("model_loaded", full_state_sha256=self.before, head_sha256=self.parent_head_sha256,
                    backbone_sha256=self.backbone_before, head_parameter_name=self.head_parameter_name)

    @property
    def parent_head(self):
        return self._parent_head.copy()

    @property
    def parent_weight(self):
        return self.parent_head

    def _event(self, event, **fields):
        record = {"event": event, **fields, "counts": dict(self.counts)}
        self.events.append(record)
        if self.event_sink is not None:
            self.event_sink(dict(record))
        return record

    def state_digest(self, exclude=()):
        value = hashlib.sha256()
        for name, tensor in sorted(self.model.state_dict().items()):
            if name in exclude:
                continue
            array = tensor.detach().cpu().contiguous().numpy()
            value.update(name.encode())
            value.update(str(array.dtype).encode())
            value.update(json.dumps(list(array.shape)).encode())
            value.update(array.tobytes())
        return value.hexdigest()

    def _install_hooks(self):
        torch = self.torch
        def model_pre(module, positional):
            self.counts["full_model_invocations"] += 1
        def model_done(module, positional, output):
            self.counts["full_model_calls"] += 1
        def backbone_pre(module, positional, kwargs):
            self.counts["backbone_invocations"] += 1
            ids = positional[0] if positional else kwargs.get("input_ids")
            if ids is None or ids.ndim != 2 or ids.dtype != torch.int64:
                raise DataModelError("backbone input is not the actual int64 token panel")
            self.counts["backbone_input_tokens"] += int(ids.numel())
        def backbone_done(module, positional, output):
            self.counts["backbone_calls"] += 1
            if output.last_hidden_state.dtype != torch.float32:
                raise DataModelError("backbone output is not native F32")
        def head_pre(module, positional):
            self.counts["head_module_invocations"] += 1
            if len(positional) != 1:
                raise DataModelError("unexpected output-head input signature")
            h = positional[0]
            if h.dtype != torch.float32 or h.shape[-1] != HEAD_SHAPE[1]:
                raise DataModelError("actual output-head input is not F32 hidden state")
            if self._active is None:
                if self._head_only is not None:
                    raise DataModelError("previous standalone head invocation did not complete")
                self.counts["head_only_invocations"] += 1
                self._head_only = {"wall_start": time.perf_counter(), "cpu_start": time.process_time(),
                    "input_shape": list(h.shape), "hidden_sha256": digest(h.detach().cpu().contiguous().numpy().tobytes())}
                self._event("head_only_started", input_shape=list(h.shape), hidden_sha256=self._head_only["hidden_sha256"])
            else:
                self._active["head_input_captures"] += 1
                capture = h[0, -1] if self._active["kind"] == "native" else h
                self._active["hidden"] = capture.detach().cpu().contiguous().numpy().copy()
        def head_done(module, positional, output):
            self.counts["head_module_calls"] += 1
            self.counts["head_module_rows"] += int(output.numel() // HEAD_SHAPE[0])
            if output.dtype != torch.float32 or output.shape[-1] != HEAD_SHAPE[0]:
                raise DataModelError("head output is not native F32 logits")
            if self._active is None:
                pending = self._head_only
                if pending is None:
                    raise DataModelError("standalone head output lacks a matching invocation")
                self.counts["head_only_calls"] += 1
                self._event("head_only_completed", input_shape=pending["input_shape"], output_shape=list(output.shape),
                    hidden_sha256=pending["hidden_sha256"], logits_sha256=digest(output.detach().cpu().contiguous().numpy().tobytes()),
                    wall_seconds=time.perf_counter() - pending["wall_start"], cpu_seconds=time.process_time() - pending["cpu_start"])
                self._head_only = None
            else:
                self._active["head_output_captures"] += 1
                capture = output[0, -1] if self._active["kind"] == "native" else output
                self._active["head_logits"] = capture.detach().cpu().contiguous().numpy().copy()
        self.hooks = [self.model.register_forward_pre_hook(model_pre), self.model.register_forward_hook(model_done),
            self.model.gpt_neox.register_forward_pre_hook(backbone_pre, with_kwargs=True),
            self.model.gpt_neox.register_forward_hook(backbone_done),
            self.output_head.register_forward_pre_hook(head_pre), self.output_head.register_forward_hook(head_done)]

    def _check_frozen_state(self):
        if self.state_digest(exclude=(self.head_parameter_name,)) != self.backbone_before:
            raise DataModelError("frozen backbone changed during observations")
        actual = digest(self.output_head.weight.detach().cpu().contiguous().numpy().tobytes())
        if actual != self._installed_head_sha256:
            raise DataModelError("head changed outside the recorded copy operation")
        return actual

    def install_head(self, weight, stage="candidate"):
        array = np.asarray(weight)
        if array.dtype.str != "<f4" or array.shape != HEAD_SHAPE or not array.flags.c_contiguous or not np.isfinite(array).all():
            raise DataModelError("install_head requires contiguous finite raw F32 (50304,128)")
        requested = digest(array.tobytes())
        self.counts["head_copy_attempts"] += 1
        self._event("head_copy_started", stage=stage, requested_sha256=requested)
        try:
            with self.torch.no_grad():
                self.output_head.weight.copy_(self.torch.from_numpy(array.copy()))
            self.counts["head_parameter_copies"] += 1
            actual = digest(self.output_head.weight.detach().cpu().contiguous().numpy().tobytes())
            if actual != requested:
                raise DataModelError("actual head copy differs from requested F32 bytes")
            self._installed_head_sha256 = actual
            return self._event("head_copy_completed", stage=stage, requested_sha256=requested, actual_sha256=actual)
        except BaseException as exc:
            self._event("head_copy_failed", stage=stage, error=type(exc).__name__, message=str(exc))
            raise

    def restore_parent_head(self):
        receipt = self.install_head(self._parent_head, stage="restore_parent")
        actual = self.state_digest()
        if actual != self.before:
            raise DataModelError("full Parent state did not restore", {"before": self.before, "after": actual})
        self._event("parent_restored", full_state_sha256=actual)
        return {**receipt, "parent_full_state_sha256": actual, "matches_loaded_parent": True}

    def _begin(self, kind, stage, tokens, **fields):
        if self._active is not None or self._head_only is not None:
            raise DataModelError("overlapping or incomplete observations are forbidden")
        self._active = {"kind": kind, "head_input_captures": 0, "head_output_captures": 0}
        return self._event(kind + "_forward_started", stage=stage,
            input_shape=list(tokens.shape), input_tokens_sha256=digest(tokens.tobytes()), **fields)

    def observe_articles(self, selection, task_offset=0, stage="articles"):
        """Four articles x128 per batch; manual backbone and selected head rows.

        article_index denotes contiguous panel group IDs (two rows per group).
        source_article_index separately preserves the public corpus indices.
        No article selection or probability assertion is made here.
        """
        torch = self.torch
        task_offset = _integer(task_offset, "task_offset")
        if not selection:
            raise DataModelError("article observation panel is empty")
        rows = [_tokens(item["tokens"], "article observation", 129) for item in selection]
        source_ids = [_integer(item["article_index"], "source article index") for item in selection]
        hidden, logits, labels, tasks, sources, prefixes, records = [], [], [], [], [], [], []
        self.partial_articles = {"hidden_batches": hidden, "logits_batches": logits,
            "labels": labels, "tasks": tasks, "source_article_index": sources,
            "prefixes": prefixes, "calls": records, "completed_batches": 0}
        self._check_frozen_state()
        for start in range(0, len(rows), 4):
            batch = np.asarray([row[:128] for row in rows[start:start + 4]], dtype="<i8")
            self.counts["manual_batch_invocations"] += 1
            self._begin("manual_batch", stage, batch, article_start=start)
            before = dict(self.counts)
            wall, cpu = time.perf_counter(), time.process_time()
            try:
                ids = torch.from_numpy(batch)
                with torch.inference_mode():
                    h = self.model.gpt_neox(ids, attention_mask=torch.ones_like(ids),
                        use_cache=False, return_dict=True).last_hidden_state
                    h = h[:, POSITIONS, :].reshape(-1, HEAD_SHAPE[1])
                    self.output_head(h)
                captured_h, captured_z = self._active["hidden"], self._active["head_logits"]
                if (self._active["head_input_captures"] != 1 or self._active["head_output_captures"] != 1
                        or any(self.counts[k] - before[k] != 1 for k in (
                            "backbone_invocations", "backbone_calls", "head_module_invocations", "head_module_calls"))
                        or self.counts["full_model_invocations"] != before["full_model_invocations"]):
                    raise DataModelError("manual observation did not execute one backbone/head pair")
                if not np.isfinite(captured_h).all() or not np.isfinite(captured_z).all():
                    raise DataModelError("nonfinite manual article observation")
                hidden.append(captured_h)
                logits.append(captured_z)
                for j, row in enumerate(rows[start:start + 4]):
                    for position in POSITIONS:
                        labels.append(int(row[position + 1]))
                        tasks.append(task_offset + start + j)
                        sources.append(source_ids[start + j])
                        prefixes.append(row[:position + 1].tolist())
                self.counts["manual_batch_calls"] += 1
                self.partial_articles["completed_batches"] += 1
                records.append(self._event("manual_batch_forward_completed", stage=stage,
                    article_start=start, input_shape=list(batch.shape), input_tokens_sha256=digest(batch.tobytes()),
                    hidden_sha256=digest(captured_h.tobytes()), logits_sha256=digest(captured_z.tobytes()),
                    wall_seconds=time.perf_counter() - wall, cpu_seconds=time.process_time() - cpu))
            except BaseException as exc:
                record = self._event("manual_batch_forward_failed", stage=stage, article_start=start,
                    error=type(exc).__name__, message=str(exc), wall_seconds=time.perf_counter() - wall)
                self.partial_articles.update(failure=record, failed_call_captures=dict(self._active))
                raise
            finally:
                self._active = None
        self._check_frozen_state()
        h, z = np.concatenate(hidden), np.concatenate(logits)
        y, task, source = np.asarray(labels, dtype="<i8"), np.asarray(tasks, dtype="<i8"), np.asarray(sources, dtype="<i8")
        observation = {"hidden": h, "logits": z, "labels": y, "article_index": task,
            "source_article_index": source, "z": z, "y": y, "task": task,
            "prefixes": prefixes, "calls": records}
        # Keep references to returned arrays, not duplicate completed batches.
        self.partial_articles = observation
        return observation

    def observe_fit(self, selection, task_offset=0, stage="fit_parent"):
        if (len(selection) != self.protocol["fit"]["articles"]
                or self.protocol["fit"]["hidden_positions"] != list(POSITIONS)):
            raise DataModelError("observe_fit panel/layout differs from frozen contract")
        return self.observe_articles(selection, task_offset, stage)

    def _native_call(self, tokens, stage, row, role):
        tokens = _tokens(tokens, "native prefix")
        torch = self.torch
        self._begin("native", stage, tokens, row=row, role=role)
        before = dict(self.counts)
        wall, cpu = time.perf_counter(), time.process_time()
        try:
            ids = torch.from_numpy(tokens[None, :])
            with torch.inference_mode():
                output = self.model(ids, attention_mask=torch.ones_like(ids), use_cache=False, return_dict=True)
                native = output.logits[0, -1]
            if native.dtype != torch.float32 or tuple(native.shape) != (HEAD_SHAPE[0],):
                raise DataModelError("complete model returned unexpected native logits")
            z = native.detach().cpu().contiguous().numpy().copy()
            self._active["native_logits"] = z
            h, head_z = self._active["hidden"], self._active["head_logits"]
            if (self._active["head_input_captures"] != 1 or self._active["head_output_captures"] != 1
                    or any(self.counts[k] - before[k] != 1 for k in (
                        "full_model_invocations", "full_model_calls", "backbone_invocations", "backbone_calls",
                        "head_module_invocations", "head_module_calls"))
                    or h.shape != (HEAD_SHAPE[1],) or not np.array_equal(z, head_z, equal_nan=True)):
                raise DataModelError("native output lacks one matching same-call head-input capture")
            if not np.isfinite(h).all() or not np.isfinite(z).all():
                raise DataModelError("nonfinite native observation")
            chosen = int(np.argmax(z))
            record = {"stage": stage, "row": row, "role": role, "input_length": len(tokens),
                "input_tokens_sha256": digest(tokens.tobytes()), "hidden_sha256": digest(h.tobytes()),
                "logits_sha256": digest(z.tobytes()), "argmax_token": chosen,
                "wall_seconds": time.perf_counter() - wall, "cpu_seconds": time.process_time() - cpu}
            return z, h, chosen, record
        except BaseException as exc:
            record = self._event("native_forward_failed", stage=stage, row=row, role=role,
                error=type(exc).__name__, message=str(exc), wall_seconds=time.perf_counter() - wall)
            self.last_failed_native = {"record": record, **self._active}
            raise
        finally:
            self._active = None

    def native_anchors(self, padded32, prompt64, solution8, include_greedy=False,
                       stage="anchors", output_dir=None):
        """40/48 complete forwards in original protection/teacher/greedy order.

        Optional output_dir must be new. Raw NaN-initialized memmaps flush each
        row before its completion event. Without it, caller must save
        partial_native in finally when execution fails.
        """
        if not isinstance(include_greedy, bool):
            raise DataModelError("include_greedy must be Boolean")
        padded = np.asarray(padded32)
        if padded.shape != (32, 128) or padded.dtype.kind not in "iu":
            raise DataModelError("protection prefixes require integer (32,128) panel")
        prefixes = []
        for row in range(32):
            length = 64 if row % 2 == 0 else 128
            if np.any(padded[row, length:] != -1):
                raise DataModelError("protection padding differs from original layout")
            prefixes.append(_tokens(padded[row, :length], "protection prefix", length))
        prompt, solution = _tokens(prompt64, "target prompt", 64), _tokens(solution8, "target solution", 8)
        count, files = (48 if include_greedy else 40), {}
        if output_dir is None:
            z = np.full((count, HEAD_SHAPE[0]), np.nan, dtype="<f4")
            h = np.full((count, HEAD_SHAPE[1]), np.nan, dtype="<f4")
        else:
            out = Path(output_dir)
            out.mkdir(parents=True, exist_ok=False)
            files = {"logits": str(out / "logits_f32.npy"), "hidden": str(out / "hidden_f32.npy")}
            z = np.lib.format.open_memmap(files["logits"], mode="w+", dtype="<f4", shape=(count, HEAD_SHAPE[0]))
            h = np.lib.format.open_memmap(files["hidden"], mode="w+", dtype="<f4", shape=(count, HEAD_SHAPE[1]))
            z[:], h[:] = np.nan, np.nan
            z.flush()
            h.flush()
        records, greedy = [], []
        self.partial_native = {"logits": z, "hidden": h, "calls": records, "greedy_tokens": greedy,
                               "files": files, "stage": stage, "completed_rows": 0}
        self._check_frozen_state()

        def flush():
            if isinstance(z, np.memmap):
                z.flush()
                h.flush()
        def call(row, role, tokens):
            try:
                raw_z, raw_h, chosen, record = self._native_call(tokens, stage, row, role)
            except BaseException:
                failed = getattr(self, "last_failed_native", {})
                raw_z, raw_h = failed.get("native_logits"), failed.get("hidden")
                if isinstance(raw_z, np.ndarray) and raw_z.shape == (HEAD_SHAPE[0],):
                    z[row] = raw_z
                if isinstance(raw_h, np.ndarray) and raw_h.shape == (HEAD_SHAPE[1],):
                    h[row] = raw_h
                flush()
                self.partial_native["failed_row"] = row
                raise
            z[row], h[row] = raw_z, raw_h
            flush()
            self.partial_native["completed_rows"] += 1
            records.append(self._event("native_forward_completed", **record))
            return chosen

        for row, tokens in enumerate(prefixes):
            call(row, "protection", tokens)
        for step in range(8):
            call(32 + step, "teacher_forced_target", np.concatenate((prompt, solution[:step])))
        if include_greedy:
            for step in range(8):
                greedy.append(call(40 + step, "greedy_target", np.concatenate((prompt, np.asarray(greedy, dtype="<i8")))))
        head_sha = self._check_frozen_state()
        return {"logits": z, "hidden": h, "z": z, "calls": records, "greedy_tokens": greedy,
            "solution_tokens": solution.tolist(), "head_sha256": head_sha, "files": files,
            "protection_rows": 32, "target_rows": 8,
            "row_layout": {"0:32": "protection", "32:40": "teacher_forced_target",
                           "40:48": "greedy_target" if include_greedy else "not executed"}}

    def close(self):
        """Remove hooks; caller restores Parent first in its finally block."""
        for handle in self.hooks:
            handle.remove()
        self.hooks = []
