"""Independent real N2 generation gate; old Bank.reward_targets stays exact."""
from hashlib import sha256
import numpy as np
import natural400_bank as bank_module
import natural400_adaptive_actor_core as core
import natural400_media as media
import memory_codec as memory
import neural_media_codecs as codec
from actor72_support import digest, same_words
from actor72_hard_cache import nonactor_identity
from a72g_contract import PROFILE, INDICES, BANK_SHA, PATHS, EXTRA_FEE_F64, CONTEXT_IDS
from a72g_typed import decode_capture, INERT

def _payload_projection(tree, emitted):
    if type(tree) is not core.Tree:
        raise TypeError("Exact new actor24 Tree")
    tree.validate()
    wanted = ((),) if tree.static else PATHS
    if len(tree.packets) != 2 or type(emitted) is not dict or set(emitted) != set(wanted):
        raise ValueError("Complete actor24 N2 hard generation")
    rows = []
    for path in wanted:
        bundle = emitted[path]
        if type(bundle) is not tuple or len(bundle) != 2:
            raise ValueError("Complete two-row output at every path")
        for i, (packet, output) in enumerate(zip(tree.packets, bundle)):
            if (type(output) is not dict or output.get("observation_identity") != packet.identity
                    or type(output.get("target_accesses")) is not int or output["target_accesses"] != 0
                    or output.get("complete_heads_consumed") != 4
                    or any(type(output.get(k)) is not tuple or len(output[k]) != 4
                           for k in ("payloads", "decoded", "visible"))):
                raise ValueError("Original target-free complete compose return")
            for mode, raw in enumerate(output["payloads"]):
                if type(raw) is not bytes or len(raw) > codec.PAYLOAD_CAP:
                    raise ValueError("Bounded actual serialized payload")
                memory.assert_visible(packet.memories[mode], output["decoded"][mode])
                if output["visible"][mode]["sha256"] != sha256(raw).hexdigest():
                    raise ValueError("Compose visible identity changed")
            rows.append({"path": path, "row": i, "observation_identity": packet.identity,
                         "payloads": output["payloads"], "target_accesses": 0})
    return {"tree_identity": tree.identity, "owner_identity": tree.owner.identity,
            "kernel_identity": tree.kernel.source_id, "input_identity": tree.input_tape.identity,
            "initial_mode": tree.owner.initial_weights.mode,
            "nonactor_identity": nonactor_identity(tree.owner), "static": tree.static,
            "extra_fee_f64": tree.qualification_initial_fee, "rows": tuple(rows)}

class TargetGate:
    """Keep the object itself outside generic Meter inputs/outputs (it owns Path)."""
    def __init__(self, bank_root, fixture, retain):
        if type(bank_root) is not str or not callable(retain):
            raise TypeError("Explicit original-bank root and retained callbacks")
        self._retain, self._fixture = retain, fixture
        self._phase, self._target_attempted = "INPUT_ADMISSION", False
        self._certificate = self._sealed = None
        self.bank = bank_module.Bank(bank_root, retain=self._bank_event)
        if self.bank.target_reads != 0 or bank_module.BANK_SHA != BANK_SHA:
            raise ValueError("Original no-target bank at admission")
        self._selected = tuple(self.bank.selected("train")[:2])
        if tuple(i for i, _ in self._selected) != INDICES:
            raise ValueError("Exactly original train rows 8 and 9")
        self._admit_observed()
        self._phase = "GENERATION_ONLY"

    def _bank_event(self, row):
        self._retain(row)
        if (row.get("operation") == "bank_read" and row.get("phase") == "request"
                and row.get("kind") == "reward-target" and self._phase != "RELEASING"):
            raise RuntimeError("Target requested before the new gate released it")

    def _admit_observed(self):
        f = self._fixture
        if (type(f) is not dict or len(f["packets"]) != 2
                or f["embedding"].shape != (2, 4, 768) or f["missing"].shape != (2, 4)):
            raise ValueError("Previously bound compact N2 primitive inputs")
        for row, (index, descriptor) in enumerate(self._selected):
            packet = f["packets"][row]; media.validate_packet(packet)
            if descriptor["mask"] != [1, 1, 1, 1] or len(descriptor["inputs"]) != 4:
                raise ValueError("Original four observed modalities")
            for mode, pin in enumerate(descriptor["inputs"]):
                raw = self.bank._take(pin, codec.PAYLOAD_CAP, "observation", index)
                if raw != packet.memories[mode].raw:
                    raise ValueError("Compact observed bytes differ from original bank")
            raw = self.bank._take(descriptor["embedding"], 12288, "embedding", index)
            if len(raw) != 12288:
                raise ValueError("Original four by768 F32 words")
            promoted = np.frombuffer(raw, dtype="<f4").astype("<f8").reshape(4, 768)
            same_words(promoted, f["embedding"][row], "Original F32 promotion")
            same_words(media.missing_fraction(packet), f["missing"][row], "Observed missing fractions")
        self.input_binding = {
            "schema": PROFILE + ":bank-input", "bank_manifest_sha256": BANK_SHA,
            "original_bank_root": str(self.bank.root), "context_ids": CONTEXT_IDS,
            "indices": INDICES, "split": "train",
            "packet_identities": tuple(p.identity for p in f["packets"]),
            "embedding_sha256": sha256(f["embedding"].tobytes()).hexdigest(),
            "missing_sha256": sha256(f["missing"].tobytes()).hexdigest(),
            "fixed_new_owner_identity": f["owner"].identity,
            "fixed_nonactor_identity": nonactor_identity(f["owner"]),
            "original_kernel_source": f["kernel"].source_id,
            "old_GM_used": False, "new_encoder_calls": 0, "target_reads": self.bank.target_reads}
        self._retain({"operation": "hard_input_binding", "phase": "returned", "value": self.input_binding})

    def seal_generation(self, store, dynamic, static, emissions, captures):
        """Actual checkpoint plus whole typed readback, with target access off."""
        if self._phase != "GENERATION_ONLY" or self._target_attempted or self.bank.target_reads != 0:
            raise RuntimeError("No target or seal retry")
        self._phase = "SEALING"
        try:
            if (type(dynamic) is not core.Tree or type(static) is not core.Tree
                    or dynamic.static or not static.static or dynamic.owner is not static.owner
                    or dynamic.owner.identity != self._fixture["owner"].identity
                    or dynamic.kernel.source_id != self._fixture["kernel"].source_id
                    or static.kernel.source_id != dynamic.kernel.source_id):
                raise ValueError("Actual same-owner dynamic and strong static comparator")
            for tree in (dynamic, static):
                tree.validate()
                same_words(tree.input_tape.embedding, self._fixture["embedding"], "Generated input")
                same_words(tree.input_tape.missing, self._fixture["missing"], "Generated missing")
                if tuple(p.identity for p in tree.packets) != self.input_binding["packet_identities"]:
                    raise ValueError("Generated packet identity")
                if tuple(map(float, tree.qualification_initial_fee)) != EXTRA_FEE_F64:
                    raise ValueError("Frozen once-only normative root surcharge")
            if type(emissions) is not dict or set(emissions) != {"dynamic", "static"}:
                raise ValueError("Both complete actual emission returns")
            projections = {"dynamic": _payload_projection(dynamic, emissions["dynamic"]),
                           "static": _payload_projection(static, emissions["static"])}
            for i in range(2):
                if emissions["dynamic"][()][i]["payloads"] != emissions["static"][()][i]["payloads"]:
                    raise ValueError("Same-owner root/static hard payloads differ")
            roles = ("dynamic_tree", "static_tree", "dynamic_emissions", "static_emissions")
            if type(captures) is not dict or set(captures) != set(roles) or len(set(captures.values())) != 4:
                raise ValueError("Four actual complete-return capture names")
            checkpoint = store.readback_checkpoint()
            from n4_return_reader import read_captures
            original = dict(read_captures(store.root, tuple(captures[r] for r in roles)))
            manifests = {}
            for role in roles:
                cap = original[captures[role]]
                manifests[role] = cap["manifest"]
                returned = cap["manifest"]["computation_returned"]
                operation = "tree_forward" if role.endswith("tree") else "emit_all"
                if (type(returned) is not dict or returned.get("role") != "actual_return_before_any_assert"
                        or returned.get("operation") != operation):
                    raise ValueError("Actual completed generation operation required")
                saved = decode_capture(cap)
                if role.endswith("tree"):
                    tree = dynamic if role == "dynamic_tree" else static
                    if (saved.get(INERT) != "natural400_adaptive_actor_core.Tree"
                            or saved["identity"] != tree.identity or saved["profile"] != core.PROFILE
                            or saved["owner"]["identity"] != tree.owner.identity
                            or saved["initial_tape"]["identity"] != tree.initial_tape.identity):
                        raise ValueError("Original actor24 tree descriptor binding")
                else:
                    mode = "dynamic" if role == "dynamic_emissions" else "static"
                    wanted = emissions[mode]
                    if set(saved) != set(wanted):
                        raise ValueError("All saved emission paths")
                    for path in wanted:
                        if type(saved[path]) is not tuple or len(saved[path]) != 2:
                            raise ValueError("All saved emission rows")
                        for actual, expected in zip(saved[path], wanted[path]):
                            if actual != expected:
                                raise ValueError("Full payload/decoded/visible returns differ")
            if store.writer.frames_acknowledged != store.writer.frames_completed or store.pending_records:
                raise RuntimeError("All generation frames must be durably acknowledged")
            self._sealed = {key: digest(value) for key, value in projections.items()}
            self._certificate = {
                "schema": PROFILE + ":generation-seal", "input_binding": self.input_binding,
                "dynamic_tree_identity": dynamic.identity, "static_tree_identity": static.identity,
                "actual_bundles": 44, "actual_payloads": 176,
                "original_compose_returns_equal_complete_typed_readback": True,
                "target_reads_at_seal": 0, "record_checkpoint": checkpoint,
                "captures": captures, "capture_manifests": manifests,
                "payload_projection_sha256": dict(self._sealed),
                "complete_normal_job_success_not_yet_claimed": True}
            self._retain({"operation": "hard_generation_seal", "phase": "returned", "value": self._certificate})
            store.flush("actual_generation_seal_before_target_release")
            self._phase = "SEALED"
            return self._certificate
        except BaseException:
            self._phase = "FAILED"
            raise

    def release_once(self, request, dynamic, static, emissions):
        """Only this instance's actual seal permits the eight original reads."""
        if (self._phase != "SEALED" or self._target_attempted or self._certificate is None
                or request != {"input_binding": self.input_binding,
                               "generation_seal_sha256": digest(self._certificate)}):
            raise RuntimeError("Matching sealed-generation release request required")
        self._target_attempted = True
        try:
            actual = {"dynamic": _payload_projection(dynamic, emissions["dynamic"]),
                      "static": _payload_projection(static, emissions["static"])}
            if {key: digest(v) for key, v in actual.items()} != self._sealed:
                raise ValueError("Generation changed after pre-target complete readback")
            self.bank._unchanged()
            if self.bank.target_reads != 0:
                raise ValueError("No prior reward-target file read")
            self._phase = "RELEASING"
            result = []
            for row, (index, descriptor) in enumerate(self._selected):
                if len(descriptor["targets"]) != 4:
                    raise ValueError("Complete original reward quartet")
                quartet = []
                for mode, pin in enumerate(descriptor["targets"]):
                    raw = self.bank._take(pin, codec.PAYLOAD_CAP, "reward-target", index)
                    self._bank_event({"operation": "target_decode", "phase": "request",
                                      "index": index, "mode": mode, "raw": raw})
                    target = codec.decode(mode, raw)
                    self._bank_event({"operation": "target_decode", "phase": "returned",
                                      "index": index, "mode": mode, "decoded": target})
                    quartet.append(target)
                quartet = tuple(quartet)
                memory.reward_corruption_check(self._fixture["packets"][row].memories, quartet)
                result.append(quartet)
            if self.bank.target_reads != 8:
                raise ValueError("Exactly eight actual target-file returns")
            self._phase = "RELEASED"
            return tuple(result)
        except BaseException:
            self._phase = "FAILED"
            raise

    def postcheck(self):
        if self._phase != "RELEASED":
            raise RuntimeError("Complete single target release required")
        result = self.bank.postcheck()
        if result["target_reads"] != 8 or result["used_files"] != 18:
            raise ValueError("Ten observed/embedding and eight target original files")
        self._phase = "COMPLETE"
        return result
