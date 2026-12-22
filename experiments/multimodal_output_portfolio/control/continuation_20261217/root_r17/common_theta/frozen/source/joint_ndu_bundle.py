"""Actual NeuralMedia joint-output bundle with F32 primal / F64 adjoint.

This module implements the accepted v2 continuous proposal interface at an
already received checkpoint. A partial checkpoint is allowed for FUNCTIONAL
validation only. It is never upgraded to a common feasible training seed here.
Terminal-only v3 fork: explicit fixed-mass legacy quality VJPs are supported.
No optimizer, parameter update, target-dependent public action, codec execution,
finite-difference parameter perturbation, file I/O or process launch is provided.
"""
import hashlib
import io
import json
import math
import struct
import zipfile
from dataclasses import dataclass
from fractions import Fraction as F

import torch
from torch.autograd.function import once_differentiable

import neural_media_model as media
import neural_media_codecs as codec
import neural_ndu_bridge as bridge
import recursive_ndu_adjoint as core
import primal32_adjoint64 as lift
import primal32_adjoint64 as feedback

ORIGIN = "677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8"
HALF = "d0827d711b067bc0cc24d3e9737487fc4688d916a6170c8d2736d92efc43544b"
TRAIN_IDS = ("P06_02", "P09_01", "P14_03", "P08_25", "P15_11", "P16_02", "P12_05", "P22_105")
PROTECTED = ("adapter_w", "adapter_b", "head0_w", "head0_b")
ARMS = ("mean", "ndu", "resource")
FIRST = tuple(4 + 9*n for n in range(8))
PROFILE = {
    "mean": core.Profile(),
    "ndu": core.Profile(alpha=0.25, beta=1.0, cubic=0.125, dt=0.125),
    "resource": core.Profile(),
}


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii")


def fraction(pair):
    need(type(pair) in (list, tuple) and len(pair) == 2, "rational pair")
    n, d = (int(x) for x in pair)
    need(d > 0 and max(abs(n).bit_length(), d.bit_length()) <= 4096, "bounded rational")
    return F(n, d)


def pair(q):
    return [str(q.numerator), str(q.denominator)]


def finite(t, dtype, shape, label):
    need(isinstance(t, torch.Tensor) and t.device.type == "cpu" and t.dtype == dtype
         and tuple(t.shape) == tuple(shape) and bool(torch.isfinite(t).all()), label)


def words(t):
    need(isinstance(t, torch.Tensor) and t.device.type == "cpu"
         and t.dtype in (torch.float32, torch.float64) and bool(torch.isfinite(t).all()),
         "finite CPU word capture")
    values = t.detach().reshape(-1).tolist()
    return struct.pack("<" + str(len(values)) + ("f" if t.dtype == torch.float32 else "d"), *values)


def public_digest(key):
    h = hashlib.sha256()
    for piece in key:
        item = bytes([piece]) if type(piece) is int else piece
        need(type(item) is bytes, "literal public key pieces")
        h.update(len(item).to_bytes(8, "big"))
        h.update(item)
    return h.hexdigest()


def parse(raw):
    def unique(items):
        result = {}
        for key, value in items:
            need(key not in result, "duplicate JSON key")
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=unique)


def admit_archive_context(raw, pin, packet, received, context, seed_sha):
    """Zero model/codec forwards. Reuse, bind and check previously decoded data.

    The ROOT-owned caller first pins the complete original manifest, independent
    receipt/leaf report, source closure, checkpoint and train packet identities.
    This function checks the actual archive against those supplied exact rows.
    """
    need(type(context) is int and 0 <= context < 8 and packet["split"] == "train"
         and packet["video_id"] == TRAIN_IDS[context], "fixed train context")
    finite(packet["embedding"], torch.float32, (4, 768), "preencoded input")
    finite(packet["mask"], torch.float32, (4,), "input mask")
    need(bool((packet["mask"] == 1).all()) and len(packet["targets"]) == 4
         and all(t[0] for t in packet["targets"]), "complete fixed targets and mask")
    need(type(raw) is bytes and len(raw) == pin["bytes"] and sha(raw) == pin["sha256"],
         "complete original archive pin")
    need(received["archive_name"] == pin["name"] and received["archive_bytes"] == len(raw)
         and received["archive_sha256"] == sha(raw)
         and received["checkpoint_sha256"] == seed_sha
         and received["video_id"] == packet["video_id"]
         and received["media_quality_independently_redecoded"] is True,
         "independent full-leaf receipt binding")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        entries = archive.infolist()
        need(len(entries) == 78 and len({e.filename for e in entries}) == 78
             and sum(e.file_size for e in entries) <= 2 << 20,
             "bounded exact original TREE/CALLS/76-media archive")
        record, calls = parse(archive.read("TREE.json")), parse(archive.read("CALLS.json"))
        need(record["checkpoint_sha256"] == seed_sha and record["video_id"] == packet["video_id"]
             and record["inputs_sha256"] == packet["input_sha256"]
             and record["targets_sha256"] == packet["target_sha256"]
             and record["decoder_route"] == "text-initial-memory-v1",
             "archive checkpoint/input/target/decoder binding")
        need(len(record["policy_nodes"]) == 9 and len(record["payloads"]) == 76
             and len(record["payload_storage"]) == 76 and len(record["leaves"]) == 73
             and len(record["first_branches"]) == 8, "complete physical catalog")
        expected = dict(model_initial=1, model_advance=8, model_policy=9, model_head=76,
                        codec_emit=76, codec_decode=76, codec_feedback=76, codec_quality=76)
        need(calls["counts"] == {k+s: v for k, v in expected.items()
                                 for s in ("_entered", "_returned")}, "original saved call menu")
        payloads = []
        for i, (p, location) in enumerate(zip(record["payloads"], record["payload_storage"])):
            mode = ("text", "image", "audio", "video").index(p["mode"])
            name = f"media/{i:03d}.{('txt','png','wav','avi')[mode]}"
            content = archive.read(name)
            need(location["name"] == name and len(content) == p["bytes"] == location["bytes"]
                 and sha(content) == p["sha256"] == location["sha256"], "literal payload identity")
            observation_bytes = bytes.fromhex(p["feedback_f64_hex"])
            need(len(observation_bytes) == 128 and p["decoded_valid"] is True
                 and p["structural_complete"] is True, "valid archived observation")
            observation = struct.unpack("<16d", observation_bytes)
            need(all(math.isfinite(v) for v in observation), "finite archived feedback")
            q = fraction(p["quality"])
            need(0 <= q <= 1, "actual payload quality")
            if mode == 0:
                need(content == bytes(packet["targets"][0][1]) and q == 1,
                     "all actual text bytes equal the target")
            payloads.append(dict(mode=mode, raw=content, feedback=observation, quality=q,
                                 head_sha256=p["head_f32_sha256"]))
        need(set(archive.namelist()) == {"TREE.json", "CALLS.json"} |
             {p["name"] for p in record["payload_storage"]}, "no extra archive namespace")
    nodes = record["policy_nodes"]
    root = (bytes.fromhex(nodes[0]["state_f32_hex"]), words(packet["mask"]))
    need(public_digest(root) == record["initial_public_sha256"]
         == nodes[0]["public_history_sha256"], "literal root identity")
    node_qc, node_qh = [], []
    for n, row in enumerate(nodes):
        need(row["legal_actions"] == list(range(5)) and row["completed_modalities"] == [True]*4,
             "five legal actions and all outputs complete")
        rawp = bytes.fromhex(row["policy_f32_hex"])
        need(len(rawp) == 20, "five original policy words")
        pp = [F.from_float(v[0]) for v in struct.iter_unpack("<f", rawp)]
        need(all(p > 0 for p in pp), "positive finite actor words")
        total = sum(pp, F(0))
        probs = [p/total for p in pp]
        quotas = [11*p for p in probs]
        floors = [q.numerator//q.denominator for q in quotas]
        left = 11-sum(floors)
        order = sorted(range(5), key=lambda j: (-(quotas[j]-floors[j]), j))
        counts = [1+f for f in floors]
        for j in order[:left]:
            counts[j] += 1
        need(row["integer_counts"] == counts and sum(counts) == 16, "original Hamilton 1+11 law")
        node_qc.append(tuple((1+11*p)/16 for p in probs))
        node_qh.append(tuple(F(k, 16) for k in counts))
    keys, classes = [], {}
    for n, branch in enumerate(record["first_branches"]):
        a, stop = n//2, 1+9*n
        first = FIRST[n]
        need(branch["first_action"] == a and branch["stop_leaf"] == stop
             and record["leaves"][stop]["payload_ids"][a] == first,
             "original physical first-head/leaf index")
        key = root + (a, payloads[first]["raw"])
        need(public_digest(key) == branch["public_key"] == nodes[n+1]["public_history_sha256"],
             "actual child public bytes")
        keys.append(key)
        classes.setdefault(key, []).append(n)
    groups = tuple(tuple(v) for v in classes.values())
    need(len(groups) == 7 and groups[0] == (0, 1) and groups[1:] == tuple((n,) for n in range(2, 8)),
         "this finite accepted-half menu: text alias and six distinct nontext classes")
    for members in groups:
        base = nodes[1+members[0]]
        obs = struct.pack("<16f", *payloads[FIRST[members[0]]]["feedback"])
        need(all(n//2 == members[0]//2 for n in members), "same public action")
        for n in members:
            need(nodes[n+1] == base and struct.pack("<16f", *payloads[FIRST[n]]["feedback"]) == obs,
                 "same public actor and same F32 feedback")
    leaves, phis, depths = [], [], []
    mass = {law: [qq[0][4]] for law, qq in (("continuous_q", node_qc), ("legacy_hamilton16", node_qh))}
    for law, qq in (("continuous_q", node_qc), ("legacy_hamilton16", node_qh)):
        for n in range(8):
            reach = qq[0][n//2]/2
            mass[law].append(reach*qq[n+1][4])
            mass[law].extend(reach*qq[n+1][m]/2 for m in range(4) for _ in range(2))
        need(sum(mass[law], F(0)) == 1 and all(p > 0 for p in mass[law])
             and mass[law] == [fraction(p) for p in received["leaf_probabilities"][law]],
             "exact received physical leaf law")
    for i, leaf in enumerate(record["leaves"]):
        depth = 0 if i == 0 else 1 if (i-1)%9 == 0 else 2
        indices = leaf["payload_ids"]
        need(len(indices) == 4 and leaf["depth"] == depth and leaf["structural_complete"] is True,
             "complete leaf depth/output tuple")
        q = tuple(payloads[k]["quality"] for k in indices)
        need(all(payloads[k]["mode"] == m for m, k in enumerate(indices))
             and q == tuple(fraction(v) for v in received["leaf_quality"][i]),
             "independently redecoded full four-output qualities")
        fee = F((10, 15, 19)[depth], 64)
        exact = sum(q, F(0))/8 + min(q)/2 - fee
        phi = F(round(exact*(1 << 32)), 1 << 32)
        need(fraction(leaf["fee"]) == fee and fraction(leaf["reward"]) == exact
             and leaf["reward_q32_raw"] == phi*(1 << 32) and 0 <= phi <= 1,
             "original fee once and original ties-even Q32 net payoff")
        leaves.append(tuple(indices)); phis.append(phi); depths.append(depth)
    quality = tuple(sum((mass[law][i]*fraction(qrow[m])
                         for i, qrow in enumerate(received["leaf_quality"])), F(0))
                    for m in (1, 2, 3) for law in ("continuous_q", "legacy_hamilton16"))
    return dict(context=context, video_id=packet["video_id"], seed_sha=seed_sha, root=root,
                child_keys=tuple(keys), classes=groups, nodes=nodes, payloads=payloads,
                leaves=tuple(leaves), depths=tuple(depths), phi=tuple(phis),
                node_qc=tuple(node_qc), node_qh=tuple(node_qh), exact_mass=mass, exact_quality=quality,
                archive_pin=dict(pin), independent_leaf_checkpoint=received["checkpoint_sha256"])


def trainable_model(raw, layout, origin_raw, expected_sha):
    need(type(raw) is bytes and len(raw) == 3308492 and sha(raw) == expected_sha
         and type(origin_raw) is bytes and len(origin_raw) == 3308492 and sha(origin_raw) == ORIGIN,
         "complete seed and original radius origin")
    model = media.from_checkpoint(raw, layout)
    offset = 0
    for name, shape in media.SHAPES:
        length = 4*math.prod(shape)
        if name in PROTECTED:
            need(raw[offset:offset+length] == origin_raw[offset:offset+length],
                 "protected original bytes, including signed zero")
        model.weights[name].requires_grad_(True)
        offset += length
    need(model.checkpoint() == (raw, layout) and offset == 3308492, "same full shared trainable model")
    return model


class _Minimum(torch.autograd.Function):
    @staticmethod
    def forward(ctx, q):
        finite(q, torch.float64, (4,), "joint four qualities")
        minimum = q.min()
        selected = (q == minimum).to(torch.float64)
        ctx.save_for_backward(selected/selected.sum())
        return minimum

    @staticmethod
    @once_differentiable
    def backward(ctx, cotangent):
        (selected,) = ctx.saved_tensors
        result = cotangent*selected
        need(bool(torch.isfinite(result).all()), "finite chosen joint supergradient")
        return result


def joint(q):
    return q.sum()/8 + _Minimum.apply(q)/2


def aligned_quality(mode, raw, target):
    need(mode in (1, 2, 3) and target[0], "valid original nontext target")
    y = torch.tensor(target[1], dtype=torch.float64, device="cpu")
    x = raw.double()
    need(y.numel() == x.numel(), "full numeric target shape")
    z, span = (x*32767, 65535) if mode == 2 else ((x+1)*127.5, 255)
    q = 1-((z-y)**2).mean()/(span*span)
    finite(q, torch.float64, (), "aligned scalar quality")
    need(0 <= float(q.detach()) <= 1, "soft quality domain, no clipping")
    return q


class LinearCapture:
    """Observe original model.linear calls; every result comes from one old call."""
    def __init__(self, model):
        self.model, self.records, self.active = model, {}, None

    def __enter__(self):
        need("linear" not in self.model.__dict__, "no pre-existing linear interceptor")
        self.original = self.model.linear
        def observed(prefix, x):
            need(self.active is not None, "linear call belongs to a charged operation")
            value = self.original(prefix, x)
            key = (self.active, prefix)
            need(key not in self.records, "one original linear primitive per operation/prefix")
            self.records[key] = (lift.primal32(x).clone(), lift.primal32(value).clone())
            return value
        self.model.linear = observed
        return self

    def call(self, key, function, *args):
        need(self.active is None, "non-reentrant original model call")
        self.active = key
        try:
            return function(*args)
        finally:
            self.active = None

    def __exit__(self, _kind, _value, _tb):
        delattr(self.model, "linear")
        return False


@dataclass(frozen=True)
class SoftReferences:
    seed_sha256: str
    context: int
    archive_sha256: str
    payload_quality_hex: tuple[str, ...]
    first_feedback_hex: tuple[str, ...]
    continuous_actor_hex: tuple[str, ...]
    six_expectation_hex: tuple[str, ...]
    joint_reference_hex: tuple[str, ...]
    canonical_rho: tuple[tuple[tuple[str, str], ...], ...]
    content_sha256: str

    def body(self):
        return dict(seed_sha256=self.seed_sha256, context=self.context,
                    archive_sha256=self.archive_sha256, payload_quality_hex=self.payload_quality_hex,
                    first_feedback_hex=self.first_feedback_hex,
                    continuous_actor_hex=self.continuous_actor_hex,
                    six_expectation_hex=self.six_expectation_hex,
                    joint_reference_hex=self.joint_reference_hex, canonical_rho=self.canonical_rho)

    def validate(self, anchor):
        need(len(self.payload_quality_hex) == 76 and len(self.first_feedback_hex) == 8
             and len(self.continuous_actor_hex) == 9 and len(self.six_expectation_hex) == 6
             and len(self.joint_reference_hex) == 73 and len(self.canonical_rho) == 7,
             "complete captured reference menu")
        need(self.seed_sha256 == anchor["seed_sha"] and self.context == anchor["context"]
             and self.archive_sha256 == anchor["archive_pin"]["sha256"]
             and sha(canonical(self.body())) == self.content_sha256, "immutable fixed references")


def constant(hexwords, shape):
    raw = bytes.fromhex(hexwords)
    need(len(raw) == 8*math.prod(shape), "reference word shape")
    result = torch.tensor([v[0] for v in struct.iter_unpack("<d", raw)],
                          dtype=torch.float64, device="cpu").reshape(shape)
    finite(result, torch.float64, shape, "detached reference")
    need(not result.requires_grad and result.grad_fn is None, "constant reference has no adjoint")
    return result


@dataclass
class JointBundle:
    context: int
    purpose: str
    seed_sha256: str
    references_sha256: str
    graph_groups: tuple[tuple[int, ...], ...]
    net_terminals: object
    resource_terminals: object
    raw_edge_weights: object
    quality_outputs: tuple
    full_leaf_qualities: object
    continuous_mass: object
    legacy_proxy_mass: object
    report: dict
    trace: dict
    parameters: tuple
    adjoint_owner: object
    attached_actor_q: dict
    attached_raw_actor: dict
    vjp_calls: int = 0
    actor_vjp_calls: int = 0


def _record_tensor(write_blob, records, name, tensor):
    raw = words(tensor)
    pin = write_blob(name, raw)
    need(type(pin) is dict and pin["bytes"] == len(raw) and pin["sha256"] == sha(raw),
         "writer returned complete actual forward bytes")
    records.append(dict(name=name, dtype=str(tensor.dtype), shape=list(tensor.shape),
                        bytes=len(raw), sha256=sha(raw), artifact=dict(pin)))
    return pin


def _build(model, packet, anchor, purpose, references, check, write_blob):
    need(purpose in ("quality", "objective") and (references is None) == (purpose == "quality"),
         "quality captures once; objective requires supplied references")
    need(model.checkpoint()[1]["sha256"] == anchor["seed_sha"], "same exact checkpoint, no candidate")
    if references is not None:
        references.validate(anchor)
    model = lift.PrimalView(model, check)
    parameters = model.adjoint_parameters
    need(len(parameters) == 16 and sum(p.numel() for p in parameters) == 827123
         and all(p.dtype == torch.float64 and p.device.type == "cpu" and p.requires_grad
                 for p in parameters), "all 16 F64 adjoints on unchanged F32 parameter coordinates")
    check()
    counters = dict(initial=0, head=0, advance=0, policy=0, captured_linear=0, initial_adapter_linear=0,
                    payload_commitments=0, state_policy_commitments=0)
    blobs, heads, soft_quality = [], {}, {}
    first_soft, states, physical_p = {}, {}, {}
    actor_qc, actor_qh, canonical_nodes, feedback_records = {}, {}, {}, []
    quality_refs, feedback_refs, actor_refs = [None]*76, [None]*8, [None]*9
    prefix = f"{purpose}/context_{anchor['context']:02d}"
    rho_groups = []
    for members in anchor["classes"]:
        weights = [anchor["node_qh"][0][n//2]/2 for n in members]
        total = sum(weights, F(0))
        rho_groups.append(tuple(tuple(pair(w/total)) for w in weights))
    if references is not None:
        need(tuple(rho_groups) == references.canonical_rho, "same fixed anchor conditional mixing")
    with LinearCapture(model) as linear:
        h0 = linear.call("initial", model.initial, packet["embedding"], packet["mask"])
        counters["initial"] += 1
        counters["initial_adapter_linear"] += 4
        finite(h0, torch.float64, (16,), "F64 carrier of original F32 initial memory")
        need(words(lift.primal32(h0)).hex() == anchor["nodes"][0]["state_f32_hex"], "initial actual F32 memory")
        _record_tensor(write_blob, blobs, prefix+"/initial.f32le", lift.primal32(h0))
        states[0] = h0

        def emit(index, state, mode, innovation):
            check()
            need(index not in heads and anchor["payloads"][index]["mode"] == mode, "unique original head index")
            argument = h0 if mode == 0 else state
            raw = linear.call("head:"+str(index), model.head, argument, mode, innovation)
            counters["head"] += 1
            finite(raw, torch.float64, (64, 257) if mode == 0 else (media.DIMENSIONS[mode],),
                   "live F64 carrier of actual original head shape and F32 values")
            need(sha(words(lift.primal32(raw))) == anchor["payloads"][index]["head_sha256"], "actual head word commitment")
            counters["payload_commitments"] += 1
            heads[index] = raw
            _record_tensor(write_blob, blobs, prefix+f"/heads/{index:03d}.f32le", lift.primal32(raw))
            q = torch.ones((), dtype=torch.float64) if mode == 0 else aligned_quality(
                mode, raw, packet["targets"][mode])
            soft_quality[index] = q
            quality_refs[index] = words(q.detach().clone()).hex() if references is None else references.payload_quality_hex[index]
            return raw

        def actor(node, state, canonical=None):
            check()
            canonical = node if canonical is None else canonical
            p = linear.call("actor:"+str(node), model.policy, state, 2 if node == 0 else 1,
                            packet["mask"], node, canonical)
            counters["policy"] += 1
            finite(p, torch.float64, (5,), "F64 carrier of actual positive F32 actor")
            need(bool((p > 0).all()) and words(lift.primal32(state)).hex() == anchor["nodes"][node]["state_f32_hex"]
                 and words(lift.primal32(p)).hex() == anchor["nodes"][node]["policy_f32_hex"],
                 "actual state and actor word commitment")
            counters["state_policy_commitments"] += 1
            physical_p[node] = p
            _record_tensor(write_blob, blobs, prefix+f"/actor_{node}.f32le", lift.primal32(p))
            _record_tensor(write_blob, blobs, prefix+f"/state_{node}.f32le", lift.primal32(state))
            return p

        def lifted_actor(node, p):
            pp = p.double()
            qc = (1+11*(pp/pp.sum()))/16
            actor_refs[node] = words(qc.detach().clone()).hex() if references is None else references.continuous_actor_hex[node]
            fixed = constant(actor_refs[node], (5,))
            base = qc.new_tensor([float(x) for x in anchor["node_qh"][node]])
            qh = base+(qc-fixed)
            finite(qc, torch.float64, (5,), "continuous floor mixture")
            finite(qh, torch.float64, (5,), "legacy-valued continuous actor proxy")
            need(bool((qc > 0).all()) and bool((qh > 0).all())
                 and abs(float(qc.detach().sum())-1) <= 2**-48
                 and abs(float(qh.detach().sum())-1) <= 2**-48
                 and words(qh) == words(base), "seed legacy forward anchor and probability domain")
            actor_qc[node], actor_qh[node] = qc, qh

        # First-stage emissions precede second-stage emissions only to form each
        # complete public-class tangent. Every original head index is called once.
        for mode in range(4):
            emit(mode, h0, mode, 0)
        lifted_actor(0, actor(0, h0))
        canonical_nodes[0] = 0
        for n in range(8):
            raw = emit(FIRST[n], h0, n//2, -1 if n%2 == 0 else 1)
            soft = (torch.zeros(16, dtype=torch.float64) if n//2 == 0 else
                    feedback.smooth_codec_feedback(n//2, raw))
            first_soft[n] = soft
            feedback_refs[n] = words(soft.detach().clone()).hex() if references is None else references.first_feedback_hex[n]
        for g, members in enumerate(anchor["classes"]):
            a, representative = members[0]//2, members[0]+1
            actual = torch.tensor(anchor["payloads"][FIRST[members[0]]]["feedback"],
                                  dtype=torch.float32, device="cpu")
            if a == 0:
                observation = actual.double()
            else:
                coefficients = [float(fraction(p)) for p in rho_groups[g]]
                current = first_soft[members[0]]*coefficients[0]
                fixed = constant(feedback_refs[members[0]], (16,))*coefficients[0]
                for n, weight in zip(members[1:], coefficients[1:]):
                    current = current + first_soft[n]*weight
                    fixed = fixed + constant(feedback_refs[n], (16,))*weight
                rec = feedback.new_record(anchor["context"], members[0], a)
                observation = feedback.anchored_feedback(current, fixed, actual, check, rec)
                need(rec["zero_offset_coordinates"] == 16 and words(lift.primal32(observation)) == words(actual),
                     "canonical feedback exact F32 anchor, including signed zero")
                feedback_records.append(rec)
            canonical_state, canonical_actor = None, None
            for n in members:
                candidate_state = linear.call("advance:"+str(n), model.advance, h0, a, observation, 1, packet["mask"])
                counters["advance"] += 1
                candidate_p = actor(n+1, candidate_state, representative)
                if canonical_state is None:
                    canonical_state, canonical_actor = candidate_state, candidate_p
                    lifted_actor(representative, canonical_actor)
                else:
                    need(words(candidate_state) == words(canonical_state)
                         and words(candidate_p) == words(canonical_actor), "alias audit forward equality")
                    actor_qc[n+1] = actor_qc[representative]
                    actor_qh[n+1] = actor_qh[representative]
                    actor_refs[n+1] = actor_refs[representative]
                    if references is not None:
                        need(references.continuous_actor_hex[n+1] == actor_refs[n+1],
                             "alias fixed references share the same actor")
                # The audit's repeated original calls are NOT distinct actor
                # decisions. All continuation uses take this canonical tensor.
                states[n+1] = canonical_state
                canonical_nodes[n+1] = representative
                for second in range(4):
                    for j, innovation in enumerate((-1, 1)):
                        emit(5+9*n+2*second+j, canonical_state, second, innovation)
        counters["captured_linear"] = len(linear.records)
        trace_linear = dict(linear.records)
    need(all(states[n] is states[k] and actor_qc[n] is actor_qc[k]
             and actor_qh[n] is actor_qh[k] for n, k in canonical_nodes.items()),
         "canonical values and tangents are shared objects, not merely equal words")
    need(set(heads) == set(range(76)) and len(first_soft) == 8
         and counters == dict(initial=1, head=76, advance=8, policy=9, captured_linear=101, initial_adapter_linear=4,
                              payload_commitments=76, state_policy_commitments=9),
         "complete original 76-head schedule, no hidden reference forward")
    anchored_q = {}
    for i in range(76):
        ref = constant(quality_refs[i], ())
        base = soft_quality[i].new_tensor(float(anchor["payloads"][i]["quality"]))
        anchored_q[i] = base+(soft_quality[i]-ref)
        need(words(anchored_q[i]) == words(base) and 0 <= float(anchored_q[i].detach()) <= 1,
             "actual quality value anchor, no clipping")
    qualities = torch.stack([torch.stack([anchored_q[i] for i in row]) for row in anchor["leaves"]])
    mass = {}
    for family, actors in (("continuous_q", actor_qc), ("legacy_proxy", actor_qh)):
        values = [actors[0][4]]
        for n in range(8):
            reach = actors[0][n//2]/2
            values.append(reach*actors[n+1][4])
            values.extend(reach*actors[n+1][m]/2 for m in range(4) for _ in range(2))
        mass[family] = torch.stack(values)
        finite(mass[family], torch.float64, (73,), "complete physical law")
        need(bool((mass[family] > 0).all()) and abs(float(mass[family].detach().sum())-1) <= 2**-47,
             "positive normalized local mass proxy")
    soft_outputs = tuple((mass[f]*qualities[:, m]).sum() for m in (1, 2, 3)
                         for f in ("continuous_q", "legacy_proxy"))
    expectation_refs = tuple(words(v.detach().clone()).hex() for v in soft_outputs) if references is None else references.six_expectation_hex
    outputs = tuple(v.new_tensor(float(q))+(v-constant(ref, ())) for v, q, ref in zip(
        soft_outputs, anchor["exact_quality"], expectation_refs))
    need(all(words(v) == words(v.new_tensor(float(q))) for v, q in zip(outputs, anchor["exact_quality"])),
         "six represented actual quality anchors; values do not replace exact gates")
    joint_values = tuple(joint(q) for q in qualities)
    joint_refs = tuple(words(v.detach().clone()).hex() for v in joint_values) if references is None else references.joint_reference_hex
    phi = torch.stack([v.new_tensor(float(q))+(v-constant(ref, ())) for v, q, ref in zip(
        joint_values, anchor["phi"], joint_refs)])
    resource = phi.new_tensor([float(F(19,64)-F((10,15,19)[d],64)) for d in anchor["depths"]])
    finite(phi, torch.float64, (73,), "full original Q32-anchored net terminal")
    need(bool(((0 <= phi) & (phi <= 1)).all())
         and words(phi) == words(phi.new_tensor([float(p) for p in anchor["phi"]])),
         "Q32 anchor and original [0,1] inverse domain; fee is not charged again")
    groups = tuple(tuple(i for n in members for i in range(1+9*n, 10+9*n)) for members in anchor["classes"])
    mu = mass["legacy_proxy"]
    edges = torch.stack([mu[i] for group in groups for i in group] +
                        [mu[0]]+[mu[list(group)].sum() for group in groups])
    finite(edges, torch.float64, (80,), "all child-conditional and root-group raw mass channels")
    need(phi.requires_grad and edges.requires_grad and all(v.requires_grad for v in outputs),
         "terminal, raw-weight and six quality paths attached to one theta")
    law_checks, largest_continuous_error = 0, F(0)
    for node in range(9):
        for family, tensor, exact in (("continuous", actor_qc[node], anchor["node_qc"][node]),
                                       ("legacy", actor_qh[node], anchor["node_qh"][node])):
            for v, q in zip(tensor.detach().tolist(), exact):
                error = abs(F.from_float(v)-q)
                need(error == 0 if family == "legacy" else error <= F(1,1 << 48),
                     "tensor actor values match independently received exact law")
                if family == "continuous":
                    largest_continuous_error = max(largest_continuous_error,error)
                law_checks += 1
    for family, tensor, exact in (("continuous", mass["continuous_q"], anchor["exact_mass"]["continuous_q"]),
                                  ("legacy", mu, anchor["exact_mass"]["legacy_hamilton16"])):
        for v, q in zip(tensor.detach().tolist(),exact):
            error = abs(F.from_float(v)-q)
            need(error == 0 if family == "legacy" else error <= F(1,1 << 48),
                 "tensor leaf masses match independent physical laws")
            if family == "continuous":
                largest_continuous_error = max(largest_continuous_error,error)
            law_checks += 1
    exact_mu = anchor["exact_mass"]["legacy_hamilton16"]
    exact_edges = ([exact_mu[i] for group in groups for i in group] +
                   [exact_mu[0]]+[sum((exact_mu[i] for i in group),F(0)) for group in groups])
    need(all(F.from_float(v) == q for v,q in zip(edges.detach().tolist(),exact_edges)),
         "all eighty raw edge weights match exact original legacy masses")
    law_checks += 80
    need(law_checks == 316, "fixed complete point-value law checks")
    reference_body = dict(seed_sha256=anchor["seed_sha"], context=anchor["context"],
                          archive_sha256=anchor["archive_pin"]["sha256"],
                          payload_quality_hex=tuple(quality_refs), first_feedback_hex=tuple(feedback_refs),
                          continuous_actor_hex=tuple(actor_refs), six_expectation_hex=expectation_refs,
                          joint_reference_hex=joint_refs, canonical_rho=tuple(rho_groups))
    captured = SoftReferences(**reference_body, content_sha256=sha(canonical(reference_body)))
    captured.validate(anchor)
    if references is not None:
        need(captured == references, "objective reuses immutable quality references, never recaptures")
    for name, tensor in (("leaf_quality", qualities), ("net_phi", phi), ("resource", resource),
                         ("raw_edges", edges), ("continuous_mass", mass["continuous_q"]),
                         ("legacy_proxy_mass", mu), ("six_quality", torch.stack(outputs))):
        _record_tensor(write_blob, blobs, prefix+"/"+name+".f64le", tensor)
    for (operation, kind), (x, y) in trace_linear.items():
        _record_tensor(write_blob, blobs, prefix+"/linear/"+operation.replace(":","_")+"_"+kind+"_input.f32le", x)
        # Policy pre-tanh words are needed for the independently declared tangent check.
        if kind == "policy":
            _record_tensor(write_blob, blobs, prefix+"/linear/"+operation.replace(":","_")+"_pre_tanh.f32le", y)
    report = dict(context=anchor["context"], purpose=purpose, seed_sha256=anchor["seed_sha"],
                  reference_sha256=captured.content_sha256, archive_pin=anchor["archive_pin"],
                  counters=counters, head_call_order=[int(k[0][5:]) for k in trace_linear if k[0].startswith("head:")],
                  canonical_nodes={str(k): v for k,v in canonical_nodes.items()},
                  public_classes=[list(g) for g in anchor["classes"]], graph_groups=[list(g) for g in groups],
                  canonical_rho=rho_groups, feedback_records=feedback_records, forward_blobs=blobs,
                  adjoint_precision=model.forward_summary(),
                  value_semantics="unaveraged_context_root", extra_reference_model_forwards=0,
                  independent_law_value_comparisons=law_checks,
                  maximum_continuous_F64_error=pair(largest_continuous_error),
                  alias_equal_weights_alone_used_as_proof=False,
                  canonical_actor_and_state_tensor_reuse=True, all16_shared_parameters=True,
                  text_feedback_derivative_zero_only=True, actual_thetaF_claimed=False,
                  min_tie_rule="uniform over represented F64 minimizers; chosen supergradient",
                  minimum_masks=[[int(float(x) == float(q.min())) for x in q.detach()] for q in qualities],
                  fee_in_Q32_anchor_once=True, probability_lift="qH(seed)+qC(theta)-qC(seed)",
                  hard_codec_Q32_Hamilton_or_F32_derivative_claimed=False)
    trace = dict(h0=lift.primal32(h0), raw_heads={i:lift.primal32(t) for i,t in heads.items()},
                 payload_qualities={i:t.detach() for i,t in anchored_q.items()},
                 first_soft={i:t.detach() for i,t in first_soft.items()},
                 states={i:lift.primal32(t) for i,t in states.items()},
                 physical_policy={i:lift.primal32(t) for i,t in physical_p.items()},
                 qc={i:t.detach() for i,t in actor_qc.items()},
                 qh={i:t.detach() for i,t in actor_qh.items()}, linear=trace_linear,
                 canonical_nodes=canonical_nodes, rho_groups=tuple(rho_groups))
    check()
    return JointBundle(anchor["context"], purpose, anchor["seed_sha"], captured.content_sha256, groups,
                       phi, resource, edges, outputs, qualities, mass["continuous_q"], mu,
                       report, trace, parameters, model, actor_qc,
                       {k:physical_p[k] for k in sorted(set(canonical_nodes.values()))}), captured


def build_quality_and_capture(model, packet, anchor, check, write_blob):
    return _build(model, packet, anchor, "quality", None, check, write_blob)


def build_objective(model, packet, anchor, references, check, write_blob):
    bundle, _ = _build(model, packet, anchor, "objective", references, check, write_blob)
    return bundle


def graph_spec(bundle, arm):
    need(arm in ARMS, "one of three declared real objectives")
    terminals = tuple("leaf_"+str(i) for i in range(73))
    profile = PROFILE[arm]
    children = tuple(bridge.BranchSpec("public_"+str(g), tuple(terminals[i] for i in group), profile)
                     for g, group in enumerate(bundle.graph_groups))
    return bridge.GraphSpec(terminals, children+(bridge.BranchSpec(
        "root", (terminals[0],)+tuple(b.name for b in children), profile),), "root")


def objective_adjoint(bundle, arm):
    need(bundle.purpose == "objective", "separate objective graph")
    values = bundle.resource_terminals if arm == "resource" else bundle.net_terminals
    answer = bridge.evaluate_outputs(graph_spec(bundle, arm), values.detach().tolist(),
                                     bundle.raw_edge_weights.detach().tolist())
    return dict(arm=arm, context=bundle.context, value=answer.value,
                seed_sha256=bundle.seed_sha256, references_sha256=bundle.references_sha256,
                terminal_words_sha256=sha(words(values)),
                weight_words_sha256=sha(words(bundle.raw_edge_weights)),
                terminal=values.new_tensor(answer.terminal_gradient),
                raw_weights=values.new_tensor(answer.edge_weight_gradient),
                max_implicit_residual=answer.max_implicit_residual,
                value_semantics="unaveraged_context_root",
                global_averaging_applied=False, profile_fixed=True)


def _native(bundle, outputs, cotangents, retain_graph, check):
    need(bundle.vjp_calls < 6, "at most six fixed VJPs on this forward graph")
    need(len(outputs) == len(cotangents), "one explicit cotangent per output")
    for out, cot in zip(outputs, cotangents):
        finite(cot, out.dtype, tuple(out.shape), "finite correctly shaped output cotangent")
    active = [(out, cot) for out, cot in zip(outputs, cotangents) if out.requires_grad]
    need(active, "at least one actual differentiable output")
    check()
    bundle.adjoint_owner.begin_reverse()
    gradients = torch.autograd.grad(tuple(x[0] for x in active), bundle.parameters,
                                    grad_outputs=tuple(x[1] for x in active),
                                    retain_graph=retain_graph, create_graph=False, allow_unused=True)
    reverse_record = bundle.adjoint_owner.end_reverse()
    bundle.vjp_calls += 1
    blocks, result = [], []
    for (name, shape), parameter, grad in zip(media.SHAPES, bundle.parameters, gradients):
        unused = grad is None
        if unused:
            grad = torch.zeros_like(parameter)
        finite(grad, torch.float64, shape, "native full-theta F64 continuous-lift VJP block")
        blocks.append(dict(name=name, shape=list(shape), source="structurally_unused_zero" if unused else "returned_tensor",
                           sha256=sha(words(grad)), protected=name in PROTECTED))
        result.append(grad.detach())
    by_name = {name: g for (name, _), g in zip(media.SHAPES, result)}
    policy = by_name["policy_b"]
    exported = policy.to(torch.float32)
    export_ok = bool(torch.isfinite(exported).all())
    diagnostic = dict(
        policy_b_f64_hex=words(policy).hex(),
        F32_export_available=export_ok,
        policy_b_export_f32_hex=words(exported).hex() if export_ok else None,
        F32_export_failure=None if export_ok else "finite F64 derivative overflows F32",
        F32_export_is_primary_native_comparison=False,
        original_v1_F32_gradient_reconstructed=False,
        parameter_order="policy_b[0:5]",
        nonzero_to_zero_indices=[i for i in range(5) if float(policy[i]) != 0 and float(exported[i]) == 0],
        reverse=reverse_record)
    check()
    return tuple(result), dict(context=bundle.context, call=bundle.vjp_calls, blocks=blocks,
                               raw_native_dtype="f64_continuous_lift", all16_blocks=True,
                               global_averaging_applied=False, policy_precision_diagnostic=diagnostic,
                               protected_projection_applied=False, protected_update_forbidden=True)


def quality_vjp(bundle, index, retain_graph, check, *, law_channel):
    """Fresh VJP: continuous law+terminal, or fixed actual legacy mass+terminal.

    No N3 gradient is reused. This is the declared local F64 lift and never
    a derivative of the actual IEEE, Hamilton, codec or Q32 implementation.
    """
    need(bundle.purpose == "quality" and type(index) is int and 0 <= index < 6,
         "one of six complete common-quality outputs")
    expected = "continuous_law_and_terminal" if index % 2 == 0 else "legacy_fixed_mass_terminal"
    need(law_channel == expected, "explicit parity-bound derivative semantics")
    original_value = bundle.quality_outputs[index]
    output = original_value
    mode = 1 + index // 2
    fixed_mass_sha256 = None
    if index % 2:
        mass = bundle.legacy_proxy_mass.detach()
        finite(mass, torch.float64, (73,), "full fixed actual legacy leaf mass")
        need(not mass.requires_grad and mass.grad_fn is None
             and bool((mass > 0).all()), "legacy mass has no law tangent")
        value = (mass * bundle.full_leaf_qualities[:, mode]).sum()
        output = original_value.detach() + (value - value.detach())
        need(words(output) == words(original_value),
             "same actual quality value; only its law tangent removed")
        fixed_mass_sha256 = sha(words(mass))
    blocks, record = _native(bundle, (output,), (torch.ones_like(output),), retain_graph, check)
    if index % 2:
        by_name = {name: g for (name, _), g in zip(media.SHAPES, blocks)}
        need(all(int(torch.count_nonzero(by_name[n])) == 0 for n in ("policy_w", "policy_b")),
             "fixed-mass terminal quality has exact zero policy adjoint")
    record.update(quality_index=index, modality=mode, quality_derivative_semantics=expected,
                  quality_value_f64_hex=words(output.detach()).hex(),
                  fixed_legacy_leaf_mass_sha256=fixed_mass_sha256,
                  quality_averaged=False, old_native_quality_gradient_reused=False,
                  hard_Hamilton_codec_Q32_F32_derivative_claimed=False)
    return blocks, record


def objective_vjp(bundle, adjoint, retain_graph, check, channel="both"):
    need(bundle.purpose == "objective" and adjoint["context"] == bundle.context
         and adjoint["global_averaging_applied"] is False and channel in ("both", "terminal", "weights"),
         "same context adjoint, one averaging outside this API")
    values = bundle.resource_terminals if adjoint["arm"] == "resource" else bundle.net_terminals
    need(adjoint["seed_sha256"] == bundle.seed_sha256
         and adjoint["references_sha256"] == bundle.references_sha256
         and adjoint["terminal_words_sha256"] == sha(words(values))
         and adjoint["weight_words_sha256"] == sha(words(bundle.raw_edge_weights)),
         "the adjoint is bound to these exact terminal/raw-weight values")
    tc = adjoint["terminal"] if channel != "weights" else torch.zeros_like(adjoint["terminal"])
    wc = adjoint["raw_weights"] if channel != "terminal" else torch.zeros_like(adjoint["raw_weights"])
    blocks, record = _native(bundle, (values, bundle.raw_edge_weights), (tc, wc), retain_graph, check)
    record.update(objective_channel=channel,
                  raw_edge_cotangent_structurally_zero=(channel == "terminal"),
                  objective_terminal_cotangent_sha256=sha(words(tc)),
                  objective_raw_edge_cotangent_sha256=sha(words(wc)))
    return blocks, record


def alias_cancellation_vjp(bundle, check):
    """Fixed functional probe only; not an objective arm or parameter update."""
    need(bundle.purpose == "objective" and bundle.attached_actor_q[1] is bundle.attached_actor_q[2],
         "this admitted half has one canonical text actor reused twice")
    value = (bundle.attached_actor_q[1]-bundle.attached_actor_q[2]).sum()
    need(float(value.detach()) == 0, "same shared alias value cancels exactly")
    return _native(bundle, (value,), (torch.ones_like(value),), False, check)


def actor_vjp(bundle, adjoint, check):
    """Five-coordinate raw-policy cotangents before the neural policy VJP.

    Autograd stops at the eight canonical F64 carriers of F32 policy values. This diagnostic
    is counted separately from each complete parameter VJP.
    """
    need(bundle.purpose == "objective" and bundle.actor_vjp_calls < 3
         and adjoint["seed_sha256"] == bundle.seed_sha256
         and adjoint["references_sha256"] == bundle.references_sha256
         and adjoint["weight_words_sha256"] == sha(words(bundle.raw_edge_weights)),
         "same bound objective and fixed actor-only diagnostic menu")
    ids = tuple(sorted(bundle.attached_raw_actor))
    need(ids == (0,1,3,4,5,6,7,8), "all eight canonical actors")
    values = bundle.resource_terminals if adjoint["arm"] == "resource" else bundle.net_terminals
    need(adjoint["terminal_words_sha256"] == sha(words(values)), "same terminal values")
    terms = [(values,adjoint["terminal"]),(bundle.raw_edge_weights,adjoint["raw_weights"])]
    terms = [(v,c) for v,c in terms if v.requires_grad]
    check()
    gradients = torch.autograd.grad(tuple(v for v,c in terms),
                                    tuple(bundle.attached_raw_actor[i] for i in ids),
                                    grad_outputs=tuple(c for v,c in terms), retain_graph=True,
                                    create_graph=False, allow_unused=False)
    bundle.actor_vjp_calls += 1
    for g in gradients:
        finite(g,torch.float64,(5,),"complete finite canonical F64 raw-actor cotangent")
    check()
    return dict(zip(ids,(g.detach() for g in gradients)))
