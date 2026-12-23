"""Frozen source interfaces and saved-tape sampling; no entropy at import/call.

Preparation artifact only: the owner must freeze this file, SOURCE_IDENTITY.json,
original sources, history, model parameters, runtime and validation protocol
before acquiring and durably saving one fresh tape. This module has never been
used to draw a new world during source recovery.
"""
import hashlib
import json
import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HISTORY_COUNT = 4304
WORLDS_PER_DOMAIN = 32
TAPE_BYTES = 131072
SLOTS_PER_DOMAIN = 4096


def _need(ok, message):
    if not ok:
        raise ValueError(message)


def _identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def _read(path, pin):
    path = Path(path)
    _need(path.is_absolute() and not path.is_symlink(), "absolute regular frozen input")
    before = path.stat()
    _need(before.st_size == pin["bytes"] <= 4 * 1024 * 1024, "bounded input extent")
    raw = path.read_bytes()
    after = path.stat()
    _need((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns,
           before.st_ctime_ns) == (after.st_dev, after.st_ino, after.st_size,
           after.st_mtime_ns, after.st_ctime_ns), "stable frozen input")
    _need(_identity(raw) == pin, "frozen input identity: " + str(path))
    return raw


def load_interfaces(np, root=ROOT):
    """Return original ctx/Actor/planning/law_graph/draw/signature.

    Call inside the owner's single-threaded, numerically pinned worker. Loading
    performs original definition loading and truth NPZ loading, but no RNG,
    schedule generation, Actor prediction, solver or value DP.
    Temporary vendor names are restored in finally; source bytes are unchanged.
    """
    root = Path(root).resolve()
    identity = json.loads((root / "SOURCE_IDENTITY.json").read_bytes())
    raw = {name: _read(root / name, pin) for name, pin in identity["files"].items()}
    vendor = "selected/event/inputs/vendor/"
    previous = {name: sys.modules.get(name) for name in ("limits", "common", "original")}
    loaded = {}
    try:
        for name in ("limits", "common", "original"):
            relative = vendor + name + ".py"
            module = types.ModuleType(name)
            module.__file__ = str(root / relative)
            module.__package__ = ""
            sys.modules[name] = module
            exec(compile(raw[relative], module.__file__, "exec"), module.__dict__)
            loaded[name] = module
    finally:
        for name, old in previous.items():
            if old is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = old
    source_root = root / "selected/event/inputs/original_sources"
    pins = json.loads(raw["selected/event/inputs/original_sources/ORIGINAL_SOURCE_PINS.json"])
    pins = {name: {key: pin[key] for key in ("bytes", "sha256")} for name, pin in pins.items()}
    counts = {}
    ctx, Actor, planning, law_graph, generator_raw = loaded["original"].load_context(
        np, source_root, pins, counts)
    adapter_relative = "selected/event/source/pinned_proposal_adapter.py"
    adapter = {"__name__": "wsp0b80_pinned_proposal_adapter", "__file__": str(root / adapter_relative)}
    exec(compile(raw[adapter_relative], adapter["__file__"], "exec"), adapter)
    draw, signature, proposal_identity = adapter["original_single_proposal"](generator_raw)
    return types.SimpleNamespace(ctx=ctx, Actor=Actor, planning=planning,
        law_graph=law_graph, draw=draw, signature=signature,
        context_counts=counts, proposal_identity=proposal_identity,
        source_identity=identity, root=root)


def load_history(root=ROOT):
    """Read exact previously exposed4304 signatures; never extend during sampling."""
    root = Path(root).resolve()
    raw = _read(root / "known_history/NEXT_KNOWN4304.private.jsonl",
        {"bytes": 1737365, "sha256": "f68617422c3876661b3b43ccd339a5744c7a0d5355f304a68cd974a869760a4b"})
    mirror = _read(root / "known_history/NEXT_KNOWN4304.sha256.bin",
        {"bytes": 137728, "sha256": "7bd594b4f820946ffae395b1d83de342f6fcfc10bb5d94da3433c0da97232140"})
    signatures = [json.loads(line) for line in raw.decode("utf-8").splitlines()]
    _need(len(signatures) == HISTORY_COUNT and all(type(x) is str for x in signatures), "history shape")
    known = frozenset(signatures)
    _need(len(known) == HISTORY_COUNT, "unique complete known history")
    _need(b"".join(hashlib.sha256(x.encode("utf-8")).digest() for x in signatures) == mirror,
          "mirror of decoded signature strings")
    return known


class _CountedRng:
    def __init__(self, rng, counts):
        self.rng = rng
        self.counts = counts

    def choice(self, *args, **kwargs):
        self.counts["rng_choice_calls"] += 1
        return self.rng.choice(*args, **kwargs)


def sample_saved_tape(np, interfaces, tape, known, namespace, record, check_budget):
    """Produce exactly64 public worlds only when owner explicitly calls this.

    Requires one already-durably-saved131072-byte tape. First32 historically
    unseen proposals per domain; peer duplicates retained as in original
    protocol. Exhaustion raises with no new entropy, replacement or partial
    adoption. record is called on every proposal; budget is checked every slot.
    Caller must save all returned worlds before ANY Actor forward.
    """
    _need(type(tape) is bytes and len(tape) == TAPE_BYTES, "one complete saved tape")
    _need(type(known) is frozenset and known == load_history(interfaces.root), "exact frozen4304 set")
    _need(type(namespace) is str and len(namespace) > 0, "predeclared namespace")
    _need(callable(record) and callable(check_budget), "owner evidence and budget callbacks")
    counts = {"rng_choice_calls": 0, "default_rng_calls": 0,
              "proposal_calls_started": 0, "proposal_calls_completed": 0}
    ctx = interfaces.ctx
    definition = {"namespace": namespace, "prior_distances": ctx.protocol["prior_distances"]}
    rows = []
    domain_receipts = {}
    for domain_index, split in enumerate(("iid", "ood")):
        domain = ctx.protocol["train_domain" if split == "iid" else "ood_domain"]
        accepted = rejected = proposed = 0
        for slot in range(SLOTS_PER_DOMAIN):
            check_budget()
            offset = (domain_index * SLOTS_PER_DOMAIN + slot) * 16
            seed = int.from_bytes(tape[offset:offset + 16], "big", signed=False)
            rng = np.random.default_rng(seed)
            counts["default_rng_calls"] += 1
            _need(type(rng.bit_generator) is np.random.PCG64, "original PCG64 generator")
            counts["proposal_calls_started"] += 1
            before = counts["rng_choice_calls"]
            public = interfaces.draw(definition, ctx, domain,
                _CountedRng(rng, counts), split, slot)
            _need(counts["rng_choice_calls"] - before == 6, "six original proposal choices")
            counts["proposal_calls_completed"] += 1
            signature = interfaces.signature(public)
            old = signature in known
            _need(public["id"] == namespace + "/" + split + "/" + str(slot), "original metadata ID")
            record({"split": split, "slot": slot, "accepted": not old,
                    "historical_match": old, "signature": signature, "public": public})
            proposed += 1
            if old:
                rejected += 1
                continue
            rows.append({"split": split, "index": accepted, "global_index": len(rows),
                         "slot": slot, "signature": signature, "public": public})
            accepted += 1
            if accepted == WORLDS_PER_DOMAIN:
                break
        _need(accepted == WORLDS_PER_DOMAIN, "saved tape exhausted; no redraw")
        domain_receipts[split] = {"accepted": accepted, "proposed": proposed,
                                  "historical_rejections": rejected}
    _need(len(rows) == 64 and counts["default_rng_calls"] <= 8192
          and counts["rng_choice_calls"] <= 49152, "fixed sample/proposal caps")
    return rows, {"domains": domain_receipts, "counts": counts,
        "retained_peer_duplicates": 64 - len({row["signature"] for row in rows}),
        "history_never_extended_during_sampling": True,
        "entropy_acquired_by_wrapper": False,
        "tape_sha256": hashlib.sha256(tape).hexdigest(),
        "known_count": HISTORY_COUNT,
        "seed_contract": {"bytes": 16, "byteorder": "big", "signed": False, "bit_generator": "PCG64"}}

