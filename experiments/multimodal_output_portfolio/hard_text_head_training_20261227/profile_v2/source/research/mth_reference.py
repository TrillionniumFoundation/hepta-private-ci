"""Read original admitted hard G; never replay its model or target source."""
from pathlib import Path
from hashlib import sha256
import numpy as np
from actor72_support import digest, same_words
from a72_composed_original import verify_original_failed_G, G_OUTPUT
from a72_composed_readonly import verify_readonly_audit
from a72g_typed import decode_capture
from actor72_hard_cache import retained_hard_projection_digest
from n4_return_reader import read_captures
import natural400_adaptive_actor_core as core
import natural400_terminal as terminal
import memory_codec as memory
from mth_contract import OWNER, PATHS, EXTRA_FEE_WORD, READONLY_JOB


def load_reference(binding, legacy_root, output, *, retain):
    """The complete audit is rechecked. G stays FAILED; new producer count is0.

    Re-reading the already released training-target capture is explicit. It is
    not a new Bank target read and is never described as held-out information.
    Only TargetView.training_text_once exposes text to the supervised proposal.
    """
    if (type(binding) is not dict or set(binding) != {"original_G", "readonly_audit"}
            or type(legacy_root) is not str or type(output) is not str or not callable(retain)):
        raise TypeError("Complete original provenance and serializable input paths")
    out = Path(output); out.mkdir(parents=False, exist_ok=False)
    original = verify_original_failed_G(binding["original_G"], out, Path(legacy_root))
    audited = verify_readonly_audit(binding["readonly_audit"], original, out)
    if audited["normal"]["job_id"] != READONLY_JOB:
        raise ValueError("Only the already completed full G readback")
    loc = original["original"]["capture_names"]
    roles = ("dynamic_tree", "static_tree", "dynamic_emissions", "static_emissions",
             "dynamic_scores", "static_scores", "generation_seal", "target_release")
    caps = dict(read_captures(G_OUTPUT / "science/records", tuple(loc[k] for k in roles)))
    values = {}; capture_pins = {}
    for role in roles:
        cap = caps[loc[role]]; m = cap["manifest"]
        if m["frame"]["manifest_sha256"] != audited["capture_identities"][loc[role]]["manifest_sha256"]:
            raise ValueError("Original nested capture identity")
        capture_pins[role] = {"name": loc[role], "manifest_sha256": m["frame"]["manifest_sha256"]}
        values[role] = decode_capture(cap, actual_actor24_classes=role.endswith("tree"))
    dynamic, static = values["dynamic_tree"], values["static_tree"]
    for tree in (dynamic, static):
        if type(tree) is not core.Tree or tree.owner.identity != OWNER:
            raise ValueError("Exact original actor24 owner/Tree; no reconstruction or reseal")
        tree.validate()
        import struct
        if any(struct.pack(">d", float(x)).hex() != EXTRA_FEE_WORD for x in tree.qualification_initial_fee):
            raise ValueError("Original extra-root fee words")
    if dynamic.static or not static.static or set(dynamic.nodes) != set(PATHS) or set(static.nodes) != {()}:
        raise ValueError("Original complete dynamic21 and independent static1")
    if (dynamic.owner.identity != static.owner.identity
            or dynamic.kernel.source_id != static.kernel.source_id
            or tuple(p.identity for p in dynamic.packets) != tuple(p.identity for p in static.packets)):
        raise ValueError("Same owner, input and event kernel")
    same_words(dynamic.input_tape.embedding, static.input_tape.embedding, "same original embedding")
    same_words(dynamic.nodes[()].head_tape.features, static.nodes[()].head_tape.features, "same original root features")
    for mode, tree in (("dynamic", dynamic), ("static", static)):
        if retained_hard_projection_digest(tree, values[mode+"_emissions"], values[mode+"_scores"]) != original["original"][mode+"_hard_projection_sha256"]:
            raise ValueError("Complete hard output and score words")
    targets = values.pop("target_release")
    if type(targets) is not tuple or len(targets) != 2 or any(type(x) is not tuple or len(x) != 4 for x in targets):
        raise ValueError("Exactly the two previously released target quartets")
    for i, (packet, target) in enumerate(zip(dynamic.packets, targets)):
        memory.reward_corruption_check(packet.memories, target)
        tid = sha256(repr(target).encode("utf-8")).hexdigest()
        for mode in ("static", "dynamic"):
            for p, rows in values[mode+"_scores"]["exact_hard_scores"].items():
                if rows[i]["target_identity"] != tid:
                    raise ValueError("Original singleton target law changed")
    public = dict(values, original_G_status="FAILED", original_G_job=original["normal"]["job_id"],
        readonly_job=audited["normal"]["job_id"], capture_pins=capture_pins,
        original_archive=original["outer_archive"]["archive_record"],
        readonly_archive=audited["archive"]["archive_record"],
        already_exposed_training_rows=(8,9), new_bank_target_reads=0)
    retain({"operation": "hard_reference_admitted", "phase": "returned",
            "capture_pins": capture_pins, "original_G_status": "FAILED",
            "owner_identity": OWNER, "target_capture_reread": True, "new_target_reads": 0})
    return public, TargetView(targets, public)


class TargetView:
    """A protocol boundary, not an unforgeable or information-theoretic capability."""
    def __init__(self, targets, reference):
        self._targets = targets
        self._reference = reference
        self._text_used = self._scores_used = False
        self._generation = None

    def training_text_once(self):
        if self._text_used:
            raise RuntimeError("No repeated alignment target exposure")
        self._text_used = True
        result = []
        for row in self._targets:
            decoded = row[0]
            if (type(decoded) is not tuple or len(decoded) != 3 or decoded[0] is not True
                    or decoded[2] != "ok"):
                raise ValueError("Original successful text decode")
            result.append(bytes(decoded[1]))
        return tuple(result)

    def seal(self, certificate):
        if (not self._text_used or self._generation is not None or type(certificate) is not dict
                or certificate.get("complete_payload_readback") is not True
                or certificate.get("bundles") != 46 or certificate.get("payloads") != 184
                or certificate.get("new_target_source_reads") != 0):
            raise RuntimeError("All new target-free endpoints must be sealed before scoring")
        self._generation = digest(certificate)

    def scoring_targets_once(self, certificate):
        if (self._scores_used or self._generation is None
                or digest(certificate) != self._generation):
            raise RuntimeError("No scoring-target access before the exact complete generation seal")
        self._scores_used = True
        return self._targets
