"""Head-only endpoints on authenticated frozen controls; these are NOT Trees."""
from dataclasses import dataclass
from fractions import Fraction
import numpy as np
import natural400_adaptive_actor_core as core
import natural400_heads as heads
import natural400_media as media
import natural400_terminal as terminal
from natural400_common import owned, finite_all
from actor72_support import digest, same_words
from mth_proposals import fixed_nontext_identity
from mth_contract import PATHS, PROFILE


def forward_retained_readout(owner, readout_tape):
    """Separate cached-domain API; it does not widen legacy heads.forward.

    The full original readout tape, not a free feature array, supplies the
    input. Its source/provenance is admitted by load_reference and the endpoint.
    The affine/tanh arithmetic fragment is the unchanged composed fragment.
    """
    heads.validate_owner(owner); readout_tape.validate()
    features = readout_tape.output
    n=len(features)
    x=owned(features)
    raws=tuple(owned(x@owner.weights[m].T+owner.biases[m]) for m in range(4))
    outputs=(owned(raws[0].reshape(n,64,257)),)+tuple(owned(np.tanh(raws[m])) for m in range(1,4))
    finite_all((*raws,*outputs))
    return heads.HeadTape(owner.identity,x,raws,outputs,
                         heads._tape_seal(owner.identity,x,raws,outputs))


@dataclass(frozen=True)
class HeadEndpoint:
    control_tree: object
    owner: object
    head_tapes: dict
    emitted: dict
    generation_identity: str

    def validate(self):
        tree = self.control_tree
        if type(tree) is not core.Tree or type(self.owner) is not core.Owner:
            raise TypeError("Explicit original control Tree and new head owner")
        tree.validate(); self.owner.validate()
        paths = ((),) if tree.static else PATHS
        if (fixed_nontext_identity(tree.owner) != fixed_nontext_identity(self.owner)
                or set(self.head_tapes) != set(paths) or set(self.emitted) != set(paths)):
            raise ValueError("Frozen nontext controls and complete head endpoint")
        for p in paths:
            t = self.head_tapes[p]
            if type(t) is not heads.HeadTape or t.owner_identity != self.owner.head_owner.identity:
                raise ValueError("Actually returned new-owner head tape")
            same_words(t.features, tree.nodes[p].head_tape.features, "fixed input features")
            if heads._tape_seal(t.owner_identity,t.features,t.raws,t.outputs) != t.identity:
                raise ValueError("New head tape words changed")
        if self.generation_identity != digest(self.record()):
            raise ValueError("Retained endpoint changed")
        return self

    def record(self):
        return {"profile": PROFILE+":head-endpoint", "original_control_tree": self.control_tree.identity,
            "original_owner": self.control_tree.owner.identity, "candidate_owner": self.owner.identity,
            "fixed_nontext_identity": fixed_nontext_identity(self.owner),
            "static": self.control_tree.static,
            "tapes":{p:{"owner_identity":t.owner_identity,"features":t.features,
                "raws":t.raws,"outputs":t.outputs,"identity":t.identity}
                for p,t in self.head_tapes.items()}, "emitted": self.emitted,
            "new_QVI_encoder_kernel_actor_calls": 0, "new_target_accesses": 0}


def generate(control_tree, owner, meter):
    """No target, label, DP, quality, or desired byte is an inference input."""
    control_tree.validate(); owner.validate()
    if fixed_nontext_identity(control_tree.owner) != fixed_nontext_identity(owner):
        raise ValueError("Head-only reuse requires every nontext parameter to be fixed")
    tapes, emitted = {}, {}
    for p in (((),) if control_tree.static else PATHS):
        node = control_tree.nodes[p]
        if node.readout_tape.owner.identity != owner.readout_weights.identity:
            raise ValueError("Exact old learned readout owner")
        tape = meter.call("retained_head_forward", forward_retained_readout,
                          owner.head_owner, node.readout_tape)
        tapes[p] = tape
        emitted[p] = tuple(media.compose(packet, tuple(a[i] for a in tape.outputs))
                           for i, packet in enumerate(control_tree.packets))
    result = HeadEndpoint(control_tree, owner, tapes, emitted, "")
    object.__setattr__(result, "generation_identity", digest(result.record()))
    meter.keep("head_endpoint_return", result.record())
    return result.validate()


def seal_all(endpoints, reference, proposals, meter):
    if type(endpoints) is not dict or set(endpoints) != {"shared_dynamic","shared_static","strong_static"}:
        raise ValueError("Three fixed endpoint modes; no hidden candidate search")
    rows, capture_names, payloads = 0, [], []
    for name, endpoint in endpoints.items():
        endpoint.validate(); projection = endpoint.record()
        capture_names.append(meter.keep("seal_endpoint_"+name, projection))
        for p, batch in endpoint.emitted.items():
            for i, output in enumerate(batch):
                if output["target_accesses"] != 0 or output["complete_heads_consumed"] != 4:
                    raise ValueError("Complete original target-free codec return")
                old = reference[("static" if endpoint.control_tree.static else "dynamic")+"_emissions"][p][i]
                if output["payloads"][1:] != old["payloads"][1:]:
                    raise ValueError("A supposedly frozen nontext hard payload changed")
                payloads.append((name,p,i,output["payloads"])); rows += 1
    if rows != 46 or endpoints["shared_dynamic"].owner.identity != endpoints["shared_static"].owner.identity:
        raise ValueError("Complete46 endpoints and same-owner static")
    for i in (0,1):
        if endpoints["shared_dynamic"].emitted[()][i]["payloads"] != endpoints["shared_static"].emitted[()][i]["payloads"]:
            raise ValueError("Same shared owner root/static hard bytes")
    checkpoint = meter.store.readback_checkpoint()
    from n4_return_reader import read_captures
    from a72g_typed import decode_capture
    originals = dict(read_captures(meter.store.root, tuple(capture_names)))
    readback_pins = []
    for name, capname in zip(endpoints,capture_names):
        cap = originals[capname]; got = decode_capture(cap)
        expected = endpoints[name].record()
        if got["emitted"] != expected["emitted"]:
            raise ValueError("All184 payloads/decoded returns must read back exactly")
        for p,t in endpoints[name].head_tapes.items():
            saved = got["tapes"][p]
            if saved["identity"] != t.identity or saved["owner_identity"] != t.owner_identity:
                raise ValueError("Saved new head identity")
            same_words(saved["features"],t.features,"retained head input")
            for k in ("raws","outputs"):
                for a,b in zip(saved[k],getattr(t,k)): same_words(a,b,"full head return")
        readback_pins.append({"name":capname,"manifest_sha256":cap["manifest"]["frame"]["manifest_sha256"]})
    realization = {}
    for name, endpoint in endpoints.items():
        key = "independent_strong_static" if name == "strong_static" else "shared_all_paths"
        p = proposals["candidates"][key]
        matches = all(out["payloads"][0] == p["texts"][i]
                      for batch in endpoint.emitted.values() for i,out in enumerate(batch))
        realization[name] = {"supported_construction":p["proposal_supported"],
                             "all_proposed_text_bytes_realized":matches,
                             "construction_usable":p["proposal_supported"] and matches}
    cert = {"profile":PROFILE+":generation-seal","bundles":46,"payloads":184,
        "complete_payload_readback":True,"capture_pins":tuple(readback_pins),
        "generation_identities":{k:v.generation_identity for k,v in endpoints.items()},
        "payloads_digest":digest(payloads),"checkpoint":checkpoint,
        "new_target_source_reads":0,"training_targets_previously_exposed":True,
        "realization":realization}
    meter.keep("complete_generation_seal",cert)
    meter.store.flush("all_new_head_payloads_before_scoring")
    return cert


def score_endpoint(endpoint, targets):
    """Same score_leaf/conditional arithmetic; distinct endpoint binding schema."""
    endpoint.validate(); tree = endpoint.control_tree
    if type(targets) is not tuple or len(targets) != 2:
        raise ValueError("Original complete previously released target quartets")
    scores, gross, moments = {}, {}, {}
    for p in (((),) if tree.static else PATHS):
        rows = tuple(terminal.score_leaf(packet,out,target,
            mode="static" if tree.static else "dynamic",depth=len(p))
            for packet,out,target in zip(tree.packets,endpoint.emitted[p],targets))
        scores[p] = rows
        gross[p] = owned(np.asarray([float(r["gross_quality"]) for r in rows],dtype="<f8"))
        moments[p] = tuple(terminal.conditional_actual((r,),(Fraction(1),)) for r in rows)
    return {"endpoint_binding":{"profile":PROFILE+":actual-head-scores",
        "generation_identity":endpoint.generation_identity,"owner_identity":endpoint.owner.identity,
        "control_tree_identity":tree.identity,"input_identity":tree.input_tape.identity},
        "exact_hard_scores":scores,"gross_quality_f64":gross,
        "singleton_target_external_moments":moments,"c0_backup_performed":False,
        "physical_path_probabilities_applied":False,"hard_codec_gradient_claimed":False}
