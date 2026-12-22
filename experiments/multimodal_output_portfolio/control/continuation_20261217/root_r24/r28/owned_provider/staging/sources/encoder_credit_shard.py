"""Independent private CPU encoder-credit shard driver.

Source-ready; native profile/asset/runtime registration must be frozen separately.
No network, installations, optimizer updates, new evaluation cohort or old-study edits.
"""
import hashlib
import json
import math
import os
from pathlib import Path
import re
import resource
import stat
import struct
import sys
import time
import traceback
import types

SCHEMA = "hepta.encoder-credit-shard-driver.v2"
WALL0 = time.monotonic()
WORK_CPU, WORK_WALL = 510, 550
PUBLISH_CPU, PUBLISH_WALL = 535, 575
FILE_CAP, INPUT_CAP = 4 << 20, 8 << 20
OUTPUT_CAP = 82 << 20
SOURCE_PACKAGE = {"bytes":441628,"sha256":"64da43c60ee84082a9c73a663e9848c068cbbe8cddc77340c14fced59cd6800f","git_blob":"335fd72bdbe44f98ce9f4d03f20e96a54dd390dd"}
SOURCE_PINS = {"foundation_component":{"bytes":30550,"sha256":"1d7a37c86e9b03882f8c17c2455d4d245b28d9d01e1b9e693627d1b4e994e882","git_blob":"af39fb1b49873e0362a89cc3755a30ac63bb199a"},"r3_core":{"bytes":101376,"sha256":"dfd83365a736e7fb348431bce42c9acec708e45a2b09f06e1ffbc76976f683a8","git_blob":"27a83e4f1de683f6315143cc554983ebfd31b722"},"original_loader":{"bytes":29784,"sha256":"0c9d83017c12894289754ffbadb31c95f39b51f3428e4a6fec7d2ab7ad506548","git_blob":"ca73850f68c5376e256ae06c2db56c0aa76d4ce4"},"original":{"bytes":42699,"sha256":"4a171e8563d4b87ebf1557560a1a6c6b737e8ee1908a8d7685bb9f99c63d61f8","git_blob":"281650ab9c84f747bf87d44b771c5837e12ae51b"},"codec":{"bytes":11489,"sha256":"628752ca394611eaa66ceaaf615e0a2ba61605734c5545368aead03af2353b36","git_blob":"1e6ede5207f0a41ab642e5d551460e025e1b5f97"},"ndu":{"bytes":21617,"sha256":"7c30a83f70bf22f46fe484d0c86342fb9d3dffc3b6c027aa4fe36f058288121d","git_blob":"496220f29ebef58f818ae9a0331ce38c8f664295"},"joint":{"bytes":34123,"sha256":"99fc1ebffbebde727a616d3a2a9f48b2209af6cbe0714bf73662d988295f6a4b","git_blob":"7df2baa1e8daac7fb930845b40462c78b96fcb2e"},"interface":{"bytes":10682,"sha256":"2d3eb109dae886f058b3675111004952069de4aa7855ea55a4c450863531aa96","git_blob":"b3bc4f487cf3256f1013ea254d7a89b55850b57c"},"seven":{"bytes":32310,"sha256":"52e440779971eebe429ba2c1ed061aa32237c9e1d1e316ff9fd9c06467bee4dd","git_blob":"5adbfcbce4319044168a6b88d31a0bca19af472b"},"residual":{"bytes":7673,"sha256":"a1e927a2f0c2054c963259d4bf1f6f2d4f881a275c254cb458d70ed71512a48d","git_blob":"5c5dededd9cb54b53b25ddd78bf700f76c816127"},"provider_support":{"bytes":6452,"sha256":"e6fdf682a5a8cc7a135866a87c5c84e50f9f1516093731e27ca54e926a985dcf","git_blob":"596b95927f701b6469535990a843d64197625f70"},"provider_producer":{"bytes":21015,"sha256":"02cdcda3b556226ef3778584cc4be1a8af8ec90a4e58f048469c538555c68a79","git_blob":"07ba1c6ca18c173835879fe355edb44ce5f7bd21"},"provider_codec":{"bytes":7793,"sha256":"434853f1eee07fc0e66006516c7370045c3c4de9a62600c099bacefb773e744f","git_blob":"7f2c83f45169bc53bdc63029402d00bc070f9ceb"},"provider_model_api":{"bytes":6684,"sha256":"b3b4a48986789f62fd96c7318e324c26409473c512776d7c19dc0624a2c5378b","git_blob":"666e56891299a6b1e8bda3674c1d46bca97e3237"},"provider_runtime_lock":{"bytes":2971,"sha256":"d42873ef856eb4d4d3f338895f590e834944a0db43547caa62407efc1078f623","git_blob":"2e57ba51cea8f9188b8099881d92517a9f99a4bc"},"provider_historical_actual":{"bytes":51958,"sha256":"66d6c7023862f056758b1f1eabff7d594eabad79cf20dc8cb7515cc80e5e5346","git_blob":"d43d32b08b4043cf9b0917f7a477cf4fc61aa946"}}
FIXED_INPUTS = {
    "SCIENCE_SOURCES.json": (SOURCE_PACKAGE["bytes"], SOURCE_PACKAGE["sha256"]),
    "CURRENT.f32": (3308492, "50e0be37fcb764789e86ecef3ec9b19ad720f1811e9f66751f0f1a27e41f6ee7"),
    "BANK_ORIGINALS.tar.gz": (1197506, "dc4935329d560550f84865584f2474f75160c94b5a806ea7875ad3126f861c52"),
    "QUALIFIED_COHORT.json": (153707, "4ff7d48eb71a09ca718621f283bb00796979dad2b1c5bbbba19a7f6f6ae4ecf7"),
    "ROOT_QUALIFICATION.json": (628168, "5a5d762c1d84dce0c7deef92222669047f3a0b7667971f33bd1ae386eebd607d"),
}
MODULES = (
    ("codec", "neural_media_codecs"),
    ("original", "neural_media_model"),
    ("ndu", "actual_ndu_assessment"),
    ("joint", "joint_core"),
    ("interface", "j4_allocation"),
    ("seven", "j4_seven_assessment"),
    ("residual", "r1_native_residual"),
    ("r3_core", "r3_core"),
    ("original_loader", "encoder_bank_loader"),
    ("foundation_component", "fresh_encoder_credit"),
)
THREADS = ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS",
           "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "BLIS_NUM_THREADS",
           "RAYON_NUM_THREADS")
IDENTITY_KEYS = ("job_id", "payload_sha256", "endpoint", "kernel_id", "session_id")
RESOURCE_NUMERIC = {
    "wall_seconds": 600, "cpu_soft_seconds": 550, "cpu_hard_seconds": 560,
    "address_space_bytes": 16 << 30, "file_bytes": 4 << 20,
    "nofile": 64, "core_bytes": 0, "nice": 15, "affinity_count": 1,
}
PROGRESS = {"phase": "SETUP", "scientific_completed": False, "publication_completed": False}
PROVIDER = None
RUNTIME = None


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def pin(raw):
    return {"bytes": len(raw), "sha256": sha(raw),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode("ascii") + b"\0" + raw).hexdigest()}


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode("ascii")


def unique(items):
    out = {}
    for key, value in items:
        need(key not in out, "duplicate JSON key")
        out[key] = value
    return out


def parse(raw):
    return json.loads(raw, object_pairs_hook=unique,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite JSON")))


def check(publish=False):
    need(time.process_time() <= (PUBLISH_CPU if publish else WORK_CPU)
         and time.monotonic() - WALL0 <= (PUBLISH_WALL if publish else WORK_WALL),
         "new finite shard science/publication budget")


def token(st):
    return (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns,
            st.st_mode, st.st_uid, st.st_nlink)


def canonical_path(path, directory=False):
    p = Path(path)
    need(p.is_absolute() and p.resolve(strict=True) == p
         and (p.is_dir() if directory else True), "existing canonical absolute path")
    return p


class Runtime:
    def __init__(self):
        need(len(sys.argv) == 1, "zero-argument managed private child")
        self.root = canonical_path(os.environ.get("HEPTA_PRIVATE_INPUT_ROOT", ""), True)
        self.attestation = canonical_path(os.environ.get("HEPTA_PRIVATE_INPUT_ATTESTATION", ""))
        need(self.attestation.name == "hepta-input-attestation.json", "fixed private attestation filename")
        self.work = canonical_path(self.attestation.parent, True)
        self.inputs, self.outputs, self.output_bytes = {}, [], 0
        self.readback_bytes = 0
        self.module_root = self.work / "ENCODER_VERIFIED_MODULES"
        self.staged = {}
        self.managed_before = {}

    def whole(self, path, cap, publish=False):
        path = Path(path)
        need(path.parent.resolve(strict=True) == path.parent, "no symlink parent")
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        try:
            before = os.fstat(fd)
            need(stat.S_ISREG(before.st_mode) and before.st_uid == os.getuid()
                 and stat.S_IMODE(before.st_mode) == 0o600 and before.st_nlink == 1
                 and 0 <= before.st_size <= cap, "bounded owner0600 single-link original")
            body, n = [], 0
            while True:
                check(publish)
                piece = os.read(fd, 65536)
                if not piece:
                    break
                n += len(piece)
                need(n <= before.st_size, "stable complete file size")
                body.append(piece)
            need(n == before.st_size
                 and token(before) == token(os.fstat(fd)) == token(os.lstat(path)),
                 "whole descriptor/path identity unchanged")
            return b"".join(body)
        finally:
            os.close(fd)

    def read(self, name, expected=None, cap=FILE_CAP):
        need(re.fullmatch(r"[A-Za-z0-9_.-]+", name) is not None, "flat private input filename")
        raw = self.whole(self.root / name, cap)
        if expected is not None:
            need((len(raw), sha(raw)) == tuple(expected), "whole fixed input pin")
        need(name not in self.inputs or self.inputs[name] == raw, "same original private input")
        self.inputs[name] = raw
        need(len(self.inputs) <= 6 and sum(map(len, self.inputs.values())) <= INPUT_CAP,
             "six-file complete private-input budget")
        return raw

    def write_file(self, path, raw, cap, output=False):
        check(True)
        need(type(raw) is bytes and len(raw) <= cap <= FILE_CAP, "complete bounded output bytes")
        need(path.parent.resolve(strict=True) == path.parent, "new artifact real parent")
        if output:
            need(len(self.outputs) < 22 and self.output_bytes + len(raw) <= OUTPUT_CAP,
                 "new 22-science-artifact bound")
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        try:
            view = memoryview(raw)
            while view:
                check(True)
                n = os.write(fd, view)
                need(n > 0, "complete artifact write")
                view = view[n:]
            os.fsync(fd)
        finally:
            os.close(fd)
        after = self.whole(path, len(raw), True)
        need(after == raw, "entire output readback")
        self.readback_bytes += len(after)
        row = {"name": path.name, **pin(raw), "whole_readback": True}
        if output:
            self.outputs.append(row)
            self.output_bytes += len(raw)
        return row

    def write(self, name, raw, cap=FILE_CAP):
        need(re.fullmatch(r"[A-Za-z0-9_.-]+", name) is not None
             and name not in ("hepta-input-attestation.json", "hepta-process-resources.json"),
             "new science artifact only")
        return self.write_file(self.work / name, raw, cap, output=True)

    def stage_modules(self, bundle):
        need(not self.module_root.exists(), "fresh verified source directory")
        self.module_root.mkdir(mode=0o700)
        for key, module_name in MODULES:
            body = bundle[key].encode("utf-8")
            path = self.module_root / (module_name + ".py")
            self.write_file(path, body, 262144)
            self.staged[key] = (path, body)
        modules = {}
        for key, module_name in MODULES:
            check()
            need(module_name not in sys.modules, "no preexisting scientific module")
            path, body = self.staged[key]
            module = types.ModuleType(module_name)
            module.__file__ = str(path)
            sys.modules[module_name] = module
            exec(compile(body, str(path), "exec"), module.__dict__)
            modules[key] = module
        return modules

    def postimages(self):
        for path, before in self.managed_before.items():
            need(self.whole(Path(path), len(before), True) == before, "complete managed receipt/driver postimage")
        for name, before in self.inputs.items():
            need(self.whole(self.root / name, len(before), True) == before, "all complete private input postimages")
        for path, before in self.staged.values():
            need(self.whole(path, len(before), True) == before, "all complete staged source postimages")

    def publish_stream(self, prefix, segments, slots, width):
        need(width in (4, 8) and slots in (4, 8), "fixed tensor stream shape")
        segments = [memoryview(segment).cast("B") for segment in segments]
        total = sum(len(segment) for segment in segments)
        need(0 < total <= slots * FILE_CAP and total % width == 0, "whole tensor stream cap")
        segment_index, offset, consumed, rows = 0, 0, 0, []
        for index in range(slots):
            check(True)
            size = min(FILE_CAP, total - consumed)
            body = bytearray()
            while len(body) < size:
                need(segment_index < len(segments), "all tensor blocks present")
                current = segments[segment_index]
                take = min(size - len(body), len(current) - offset)
                body.extend(current[offset:offset + take])
                offset += take
                if offset == len(current):
                    segment_index += 1
                    offset = 0
            raw = bytes(body)
            need(len(raw) == size and size % width == 0, "word-aligned chunk without truncation")
            row = self.write(prefix + "_" + str(index).zfill(2) + ".bin", raw)
            rows.append({"stream_byte_offset": consumed, "reserved_empty": size == 0, **row})
            consumed += size
        need(consumed == total and segment_index == len(segments) and offset == 0,
             "all complete named tensor bytes consumed")
        return {"word_bytes": width, "bytes": total, "words": total // width, "chunks": rows}


def verify_request(rt, request):
    fields = {"schema", "shard_index", "asset_root", "task_id", "account",
              "process_profile", "input_attestation_schema", "resource_receipt_schema",
              "private_protocol_sha256", "resource_profiles_sha256",
              "new_registration_sha256", "expected_python_executable"}
    need(type(request) is dict and set(request) == fields
         and request["schema"] == "hepta.encoder-credit-shard-request.v2"
         and type(request["shard_index"]) is int and request["shard_index"] in (0, 1),
         "complete new two-shard request")
    for name in ("private_protocol_sha256", "resource_profiles_sha256", "new_registration_sha256"):
        need(re.fullmatch(r"[0-9a-f]{64}", request[name] or "") is not None,
             "ROOT-frozen complete new protocol/registration source pin")
    need(request["account"] in ("qiqian", "sunfo", "tomas")
         and type(request["task_id"]) is str and re.fullmatch(r"[A-Za-z0-9_.-]{1,128}", request["task_id"]),
         "explicit single normal Colab account and new task identity")
    need(request["task_id"] != "ndu-n12-output-portfolio-private-minimax-v1", "old unknown request excluded")
    profile = request["process_profile"]
    need(type(profile) is dict and type(profile.get("name")) is str
         and profile["name"] != "private-cpu-process-60-v1"
         and all(profile.get(k) == v for k, v in RESOURCE_NUMERIC.items()),
         "independent 600-second CPU profile; old sixty-second profile unchanged")
    need(profile.get("scope") == "scientific-child-process"
         and profile.get("cgroup_enforced") is False
         and profile.get("aggregate_memory_or_CPU_quota_claimed") is False,
         "per-process limits are not an aggregate memory guarantee")
    need(type(request["input_attestation_schema"]) is str
         and type(request["resource_receipt_schema"]) is str,
         "exact deployed new protocol receipt names")
    att_raw = rt.whole(rt.attestation, 65536)
    resources_path = rt.work / "hepta-process-resources.json"
    res_raw = rt.whole(resources_path, 65536)
    att, res = parse(att_raw), parse(res_raw)
    need(att["schema"] == request["input_attestation_schema"]
         and res["schema"] == request["resource_receipt_schema"],
         "actual new private receipt schemas")
    need(att["input_root"] == str(rt.root)
         and att["all_file_bytes_verified_before_child"] is True
         and att["all_file_bytes_unchanged_after_child"] is None,
         "actual before-child private receipt")
    expected_files = [{"name": name, "bytes": len(body), "sha256": sha(body)}
                      for name, body in rt.inputs.items()]
    need(sorted(att["files"], key=lambda x: x["name"]) == sorted(expected_files, key=lambda x: x["name"])
         and att["total_bytes"] == sum(map(len, rt.inputs.values()))
         and {p.name for p in rt.root.iterdir()} == set(rt.inputs),
         "every actual private file, no added input")
    need(att["router_binding"]["task_id"] == request["task_id"],
         "normal task-owned router identity")
    need(res["identity"] == {k: att[k] for k in IDENTITY_KEYS}
         and res["profile"] == profile and res["pid"] == os.getpid()
         and res["cgroup_enforced"] is False and res["source_imports_before_limits"] is False,
         "same actual managed child and profile")
    self_raw = rt.whole(canonical_path(__file__), 262144)
    need(res["code_sha256"] == sha(self_raw), "actual executed whole driver source")
    rt.managed_before = {str(rt.attestation): att_raw, str(resources_path): res_raw,
                         str(canonical_path(__file__)): self_raw}
    exact_limits = {
        "CPU": (resource.RLIMIT_CPU, (550, 560)),
        "AS": (resource.RLIMIT_AS, (16 << 30, 16 << 30)),
        "FSIZE": (resource.RLIMIT_FSIZE, (4 << 20, 4 << 20)),
        "NOFILE": (resource.RLIMIT_NOFILE, (64, 64)),
        "CORE": (resource.RLIMIT_CORE, (0, 0)),
    }
    for name, (kind, target) in exact_limits.items():
        actual = tuple(resource.getrlimit(kind))
        need(actual == target and res["actual_rlimits"][name] == list(actual),
             "exact actually admitted new finite process limit: " + name)
    need(len(os.sched_getaffinity(0)) == 1
         and res["affinity"] == sorted(os.sched_getaffinity(0))
         and os.nice(0) == res["nice"] >= 15, "actual single CPU and priority")
    need(sys.version.split()[0] == "3.12.3" and sys.byteorder == "little"
         and os.path.realpath(sys.executable) == request["expected_python_executable"]
         and res["python_executable"] == sys.executable,
         "prepared exact native environment interpreter")
    need(all(os.environ.get(key) == "1" for key in THREADS)
         and os.environ.get("HF_HUB_OFFLINE") == "1"
         and os.environ.get("TRANSFORMERS_OFFLINE") == "1"
         and os.environ.get("PYTHONDONTWRITEBYTECODE") == "1",
         "prepared offline single-thread environment")
    return {"input_attestation_before": pin(att_raw), "resources": pin(res_raw),
            "actual_child_identity": dict(res["identity"]), "actual_profile": profile,
            "actual_rlimits": res["actual_rlimits"], "driver_source": pin(self_raw),
            "actual_python_executable": sys.executable,
            "resolved_python_executable": os.path.realpath(sys.executable),
            "private_protocol_source_authenticity_verified_inside_child": False,
            "normal_route_and_source_installation_authenticity_owned_by_ROOT": True}


def run_shard():
    global RUNTIME, PROVIDER
    os.umask(0o077)
    sys.dont_write_bytecode = True
    rt = Runtime()
    RUNTIME = rt
    for name, identity in FIXED_INPUTS.items():
        rt.read(name, identity)
    request_raw = rt.read("ENCODER_REQUEST.json", cap=65536)
    request = parse(request_raw)
    operational = verify_request(rt, request)
    bundle = parse(rt.inputs["SCIENCE_SOURCES.json"])
    need(type(bundle) is dict and set(bundle) == set(SOURCE_PINS), "whole sixteen-source package")
    for name, identity in SOURCE_PINS.items():
        need(type(bundle[name]) is str and pin(bundle[name].encode("utf-8")) == identity,
             "full exact staged scientific/provider source: " + name)
    qualification = parse(rt.inputs["ROOT_QUALIFICATION.json"])
    point = pin(rt.inputs["CURRENT.f32"])
    need(qualification["passed"] is True and qualification["accepted"] is True
         and qualification["logical_eligible"] is True
         and qualification["candidate"] == point
         and qualification["cohort_decoded"] == pin(rt.inputs["QUALIFIED_COHORT.json"])
         and qualification["candidate_sphere"]["inside"] is True,
         "whole independently qualified accepted generator and cohort")
    admitted = parse(rt.inputs["QUALIFIED_COHORT.json"])
    need(canonical(admitted) == rt.inputs["QUALIFIED_COHORT.json"],
         "complete canonical original cohort")
    PROGRESS["phase"] = "LOAD_EXACT_SOURCES"
    import torch
    need(torch.__version__ == "2.14.1+cpu" and torch.version.cuda is None,
         "prepared matching CPU backend")
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.manual_seed(0)
    torch.use_deterministic_algorithms(True)
    modules = rt.stage_modules(bundle)
    core, loader, component = modules["r3_core"], modules["original_loader"], modules["foundation_component"]
    loader.check = check

    class BankInputs:
        def read(self, name, identity=None, cap=FILE_CAP):
            if name == "BANK_ORIGINALS.tar.gz":
                body = rt.inputs[name]
            elif name == "ENCODER_ACTUAL.json":
                body = bundle["provider_historical_actual"].encode("utf-8")
            else:
                raise ValueError("unregistered bank input")
            need(len(body) <= cap and (identity is None or (len(body), sha(body)) == tuple(identity)),
                 "original loader whole input identity")
            return body

    packets, cache = loader.load_bank(BankInputs(), torch, core.codec, core.joint, "train")
    need(cache["actual_validation_codec_decodes"] == 64 and cache["new_encoder_forwards"] == 0
         and cache["new_encoder_VJP"] == 0, "original whole-bank validation counted separately")
    model = core.original.from_checkpoint(rt.inputs["CURRENT.f32"], core.joint.layout_for(rt.inputs["CURRENT.f32"]))
    need(core.original.tensor_words(packets[0]["actor"]["embedding"])
         and len(packets) == 8, "existing TRAIN8 cached comparators")
    material = {name: bundle["provider_" + name].encode("utf-8") for name in component.MATERIAL_SHA256}
    PROGRESS["phase"] = "LOAD_ACTUAL_PROVIDER"
    provider = component.FreshEmbeddingGemma2(request["asset_root"], material, check, request["shard_index"])
    PROVIDER = provider
    PROGRESS["phase"] = "FRESH_FOUNDATION_FORWARD_AND_PARAMETER_VJP"
    science, gradients = component.fullgraph_credit_shard4(provider, core, model, packets, admitted, check)
    check()
    need(science["status"] == "COMPLETE_SHARED_ENCODER_SHARD"
         and science["shard_index"] == request["shard_index"]
         and science["global_context_weight"] == ["1", "8"]
         and science["complete_global_credit"] is False,
         "one complete finite shard, never a partial global result")
    PROGRESS["scientific_completed"] = True
    PROGRESS["phase"] = "FULL_TENSOR_PUBLICATION"
    origin = rt.publish_stream("ENCODER_ORIGIN", provider.selected_origin, 4, 4)
    streams = {"origin_f32": origin}
    for label, arm in (("mean", "mean"), ("ndu", "implicit_cubic_q8over9")):
        segments = []
        for tensor in gradients[arm]:
            need(tensor.dtype == torch.float64 and tensor.device.type == "cpu"
                 and bool(torch.isfinite(tensor).all()), "complete finite shared F64 contribution")
            segments.append(memoryview(tensor.detach().contiguous().numpy().astype("<f8", copy=False)))
        streams[label + "_f64"] = rt.publish_stream("ENCODER_" + label.upper(), segments, 8, 8)
    need(origin["words"] == provider.selected_words
         and all(streams[k]["words"] == provider.selected_words for k in ("mean_f64", "ndu_f64")),
         "all three complete streams cover identical selected named blocks")
    blocks, word_offset = [], 0
    for name, parameter in zip(component.SELECTED_NAMES, provider.parameters):
        blocks.append({"name": name, "shape": list(parameter.shape), "words": parameter.numel(),
                       "stream_word_offset": word_offset})
        word_offset += parameter.numel()
    need(word_offset == provider.selected_words, "complete contiguous named block layout")
    rt.postimages()
    operational["input_attestation_before_unchanged_inside_child"] = True
    operational["resource_receipt_and_driver_source_unchanged_inside_child"] = True
    usage = resource.getrusage(resource.RUSAGE_SELF)
    report = {
        "schema": SCHEMA, "status": "COMPLETE_ENCODER_CREDIT_SHARD",
        "scientific_completed": True, "all_complete_tensor_streams_published": True,
        "global_credit_complete": False, "both_shards_required": True,
        "shard_index": request["shard_index"], "context_indices": science["context_indices"],
        "request": pin(request_raw), "new_registration_sha256": request["new_registration_sha256"],
        "inputs": {name: pin(body) for name, body in rt.inputs.items()},
        "operational": operational, "bank_validation": cache, "science": science,
        "runtime": {"python_full": sys.version, "python": sys.version.split()[0],
                    "torch": torch.__version__, "torch_git_version": torch.version.git_version,
                    "torch_config": torch.__config__.show(),
                    "torch_config_sha256": sha(torch.__config__.show().encode("utf-8")),
                    "numpy": provider.np.__version__, "device": "cpu",
                    "actual_installed_packages": provider.lock["packages"]},
        "named_parameter_blocks": blocks, "tensor_streams": streams,
        "new_foundation_input_codec_decodes": 16, "bank_validation_codec_decodes": 64,
        "downstream_shadow_numeric_decodes": 12,
        "full_input_and_source_postimages_equal": True,
        "foundation_parameters_updated": False, "generator_parameters_updated": False,
        "new_actual_generated_media": 0, "new_optimizer_steps": 0, "new_EVAL_forwards": 0,
        "cpu_seconds_before_final_publication": time.process_time(),
        "wall_seconds_before_final_publication": time.monotonic() - WALL0,
        "reported_peak_RSS_bytes": usage.ru_maxrss * 1024,
        "RSS_scope": "Linux scientific child high-water mark, not an aggregate quota",
        "complete_global_gradient_or_new_candidate_acceptance_claimed": False,
    }
    report_row = rt.write("ENCODER_SHARD_RESULT.json", canonical(report), 1 << 20)
    manifest = {"schema": "hepta.encoder-credit-shard-artifacts.v2",
                "status": "COMPLETE_ARTIFACT_PUBLICATION",
                "shard_index": request["shard_index"], "request": pin(request_raw),
                "result": report_row, "files": list(rt.outputs),
                "total_file_bytes_before_manifest": rt.output_bytes,
                "all_whole_readback": True, "tensor_streams": streams,
                "complete_global_credit": False,
                "mandatory_managed_receipts": ["hepta-input-attestation.json", "hepta-process-resources.json"]}
    manifest_row = rt.write("ENCODER_SHARD_MANIFEST.json", canonical(manifest), 1 << 20)
    rt.postimages()
    check(True)
    PROGRESS["publication_completed"] = True
    PROGRESS["phase"] = "COMPLETE"
    print(json.dumps({"schema": SCHEMA, "status": report["status"],
                      "shard_index": request["shard_index"],
                      "scientific_completed": True, "publication_completed": True,
                      "global_credit_complete": False, "report": report_row,
                      "manifest": manifest_row, "output_files": len(rt.outputs),
                      "output_bytes": rt.output_bytes}, sort_keys=True, allow_nan=False), flush=True)
    check(True)


def failure_record(error):
    counters = None
    if PROVIDER is not None:
        counters = {"forward_attempts": PROVIDER.forward_attempts,
                    "completed_forwards": PROVIDER.completed_forwards,
                    "parameter_vjp_attempts": PROVIDER.parameter_vjp_attempts,
                    "completed_parameter_vjps": PROVIDER.completed_parameter_vjps,
                    "tower_calls": dict(PROVIDER.tower_calls)}
    record = {"schema": SCHEMA, "status": "ENCODER_SHARD_FAILED",
              "progress": dict(PROGRESS), "partial_provider_counters": counters,
              "completed_forwards_meaning": "complete historical unit-word equality passed",
              "first_unit_mismatch": (PROVIDER.first_unit_mismatch if PROVIDER is not None else None),
              "matched_forward_records": (list(PROVIDER.forward_records) if PROVIDER is not None else []),
              "error_type": type(error).__name__, "error": str(error)[:2048],
              "no_silent_retry": True, "global_credit_complete": False,
              "candidate_acceptance_claimed": False,
              "completed_outputs": list(RUNTIME.outputs) if RUNTIME is not None else []}
    print(json.dumps(record, sort_keys=True, allow_nan=False), flush=True)


if __name__ == "__main__":
    try:
        run_shard()
    except BaseException as error:
        failure_record(error)
        raise
