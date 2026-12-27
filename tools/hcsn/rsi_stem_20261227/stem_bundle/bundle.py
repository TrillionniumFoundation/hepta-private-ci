"""One immutable HCSN core with independently typed market and worker views.

This packages already edited weights. It performs no training, calibration or
state transfer between domains. Original role runtimes retain their decoders.
"""
import argparse
import copy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys

import torch

SCHEMA = "hepta.hcsn.shared-stem-bundle.v1"
MARKET = "market_observation_v3"
WORKER = "worker_execution_v1"


def sha_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as stream:
        for chunk in iter(lambda: stream.read(8 * 1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def json_digest(value):
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(encoded.encode()).hexdigest()


def read_bound(path, expected):
    with open(path, "rb") as stream:
        digest = hashlib.sha256()
        for chunk in iter(lambda: stream.read(8 * 1024 * 1024), b""):
            digest.update(chunk)
        size = stream.tell()
        if digest.hexdigest() != expected:
            raise ValueError("artifact SHA mismatch")
        stream.seek(0)
        payload = torch.load(stream, map_location="cpu", weights_only=True)
    return payload, dict(path=str(Path(path).resolve()), sha256=expected, bytes=size)


def _module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value


def role_modules(source):
    """Isolate the two historical scripts' generic common/data module names."""
    source = Path(source).resolve()
    previous_path = list(sys.path)
    previous = {name: sys.modules.get(name) for name in ("common", "data")}
    sys.path.insert(0, str(source))
    try:
        residual = source / "prediction_residual_phase"
        residual_common = _module("_bundle_residual_common", residual / "common.py")
        sys.modules["common"] = residual_common
        residual_runtime = _module("_bundle_residual_runtime", residual / "runtime.py")
        worker = source / "worker_cost_phase"
        worker_common = _module("_bundle_worker_common", worker / "common.py")
        sys.modules["common"] = worker_common
        sys.modules["data"] = _module("_bundle_worker_data", worker / "data.py")
        worker_runtime = _module("_bundle_worker_runtime", worker / "phase.py")
        return residual_common, residual_runtime, worker_common, worker_runtime
    finally:
        sys.path[:] = previous_path
        for name, value in previous.items():
            if value is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = value


def source_identity(source, parent_sources):
    source = Path(source).resolve()
    names = set(parent_sources) | {
        "prediction_residual_phase/common.py", "prediction_residual_phase/runtime.py",
        "prediction_residual_phase/collect.py", "prediction_residual_phase/fit.py",
        "worker_cost_phase/common.py", "worker_cost_phase/data.py",
        "worker_cost_phase/fit.py", "worker_cost_phase/phase.py",
    }
    actual = {name: sha_file(source / name) for name in sorted(names)}
    if any(actual[name] != expected for name, expected in parent_sources.items()):
        raise ValueError("parent model source changed")
    actual["stem_bundle/bundle.py"] = sha_file(__file__)
    return actual


def _core_config(config):
    return {name: value for name, value in config.items() if name not in ("input_dim", "heads")}


def _tensor_manifest(state, hash_tensor):
    return {name: dict(shape=list(value.shape), dtype=str(value.dtype),
                      elements=value.numel(), sha256=hash_tensor(value))
            for name, value in sorted(state.items())}


def build_payload(market, worker, bindings, source):
    rc, rr, wc, _ = role_modules(source)
    if market.get("version") != rc.SCHEMA or market.get("decoder") != rr.DECODER:
        raise ValueError("market input must use the qualified residual decoder")
    if worker.get("schema") != wc.SCHEMA or worker.get("definition") != wc.DEFINITION:
        raise ValueError("worker input must use the qualified typed role definition")
    if market["lineage"]["arm"] != "all" or worker["lineage"]["initial_body"] is not False:
        raise ValueError("shared research bundle requires the edited transfer arms")
    if _core_config(market["config"]) != _core_config(worker["config"]):
        raise ValueError("core configurations differ")
    if market["body_dtype"] != worker["body_dtype"]:
        raise ValueError("body precision differs")
    if market["parent_model_source_hashes"] != worker["parent_sources"]:
        raise ValueError("parent model sources differ")
    if worker["phase_sources"] != wc.sources():
        raise ValueError("worker phase source differs from trained artifact")
    if market["lineage"].get("phase_sources") != rc.source_hashes():
        raise ValueError("residual phase source differs from trained artifact")
    if json_digest(market["normalization"]) != market["lineage"]["normalization_digest"]:
        raise ValueError("market normalization binding differs")
    if json_digest({name: wc.tensor_hash(value) for name, value in worker["model"].items()}) != worker["weights_digest"]:
        raise ValueError("worker tensor manifest differs")
    core = {name: value for name, value in market["model"].items() if name.startswith("blocks.")}
    other_core = {name: value for name, value in worker["model"].items() if name.startswith("blocks.")}
    if not core or set(core) != set(other_core):
        raise ValueError("core tensor keys differ")
    for name, value in core.items():
        other = other_core[name]
        if value.dtype != other.dtype or value.shape != other.shape or not torch.equal(value, other):
            raise ValueError("core tensor differs: " + name)
    domains = {}
    for domain, original in ((MARKET, market), (WORKER, worker)):
        private = {name: value for name, value in original["model"].items() if not name.startswith("blocks.")}
        if any(not (name.startswith("input_projection.") or name.startswith("heads.")) for name in private):
            raise ValueError("unexpected domain tensor")
        domains[domain] = dict(metadata={name: value for name, value in original.items() if name != "model"},
                               tensors=private, source_artifact=bindings[domain])
    all_tensors = dict(core)
    for domain, row in domains.items():
        all_tensors.update({domain + "/" + name: value for name, value in row["tensors"].items()})
    if any(not torch.isfinite(value).all() for value in all_tensors.values()):
        raise ValueError("nonfinite tensor in bundle")
    manifest = _tensor_manifest(all_tensors, wc.tensor_hash)
    core_elements = sum(value.numel() for value in core.values())
    contracts = {name: dict(metadata=row["metadata"], source_artifact=row["source_artifact"])
                 for name, row in domains.items()}
    return dict(schema=SCHEMA, core_config=_core_config(market["config"]),
                core=core, domains=domains, body_dtype=market["body_dtype"],
                domain_contract_digest=json_digest(contracts),
                sources=source_identity(source, market["parent_model_source_hashes"]),
                tensor_manifest=manifest, tensor_manifest_digest=json_digest(manifest),
                unique_parameters=sum(value.numel() for value in all_tensors.values()),
                core_parameters=core_elements, duplicate_core_elements_removed=core_elements,
                tensor_bytes=sum(value.numel() * value.element_size() for value in all_tensors.values()),
                policy=dict(training_updates=0, shared_parameters=True,
                            state="cold independent call per domain; no cross-domain state transfer",
                            simultaneous_role_training=False, native_owner_receipt=None,
                            authority="advisory_only", action_proposal=None,
                            general_foundation_quality_established=False))


class SharedStemBank(torch.nn.Module):
    """Two source-verified readout views, backed by the same module objects.

    Market calls preserve the supplied window geometry. Worker calls preserve
    the trained batch=1,time=1 cold profile. This class owns no evolving session
    state; persistent stream adapters must bind their own domain/scope/profile.
    """
    def __init__(self, payload, source, *, device="cpu"):
        super().__init__()
        if payload.get("schema") != SCHEMA:
            raise ValueError("unsupported shared stem schema")
        source = Path(source).resolve()
        if any(sha_file(source / name) != expected for name, expected in payload["sources"].items()):
            raise ValueError("bundle source identity changed")
        rc, rr, wc, wr = role_modules(source)
        self.metadata = {name: copy.deepcopy(value) for name, value in payload.items()
                         if name not in ("core", "domains", "tensor_manifest")}
        self.domain_metadata = {name: copy.deepcopy(row["metadata"]) for name, row in payload["domains"].items()}
        contracts = {name: dict(metadata=row["metadata"], source_artifact=row["source_artifact"])
                     for name, row in payload["domains"].items()}
        if json_digest(contracts) != payload["domain_contract_digest"]:
            raise ValueError("serialized domain contract changed")
        if set(contracts) != {MARKET, WORKER}:
            raise ValueError("bundle must contain exactly the two qualified domains")
        if any(_core_config(meta["config"]) != payload["core_config"] for meta in self.domain_metadata.values()):
            raise ValueError("domain core configuration differs")
        tensors = dict(payload["core"])
        for name, row in payload["domains"].items():
            tensors.update({name + "/" + key: value for key, value in row["tensors"].items()})
        if _tensor_manifest(tensors, wc.tensor_hash) != payload["tensor_manifest"]:
            raise ValueError("bundle tensor identity changed")
        if json_digest(payload["tensor_manifest"]) != payload["tensor_manifest_digest"]:
            raise ValueError("bundle manifest identity changed")
        config_type, model_type, worker_head = wc.model_classes(source)
        for name in ("config", "model"):
            if Path(sys.modules[name].__file__).resolve() != source / (name + ".py"):
                raise ValueError("imported model source path differs")
        views = {}
        for domain in (MARKET, WORKER):
            meta = self.domain_metadata[domain]
            model = model_type(config_type(**meta["config"]), device="meta", dtype=getattr(torch, payload["body_dtype"]))
            if domain == MARKET:
                model.heads["prediction"] = rr.FloatReadout(model.config.width, 4, device="meta", dtype=torch.float32)
            else:
                for name, dimension in (("cost_log", 1), ("exit_class", 2)):
                    model.heads[name] = worker_head(model.config.width, dimension, device="meta", dtype=torch.float32)
            state = dict(payload["core"], **payload["domains"][domain]["tensors"])
            model.load_state_dict(state, strict=True, assign=True)
            views[domain] = model
        views[WORKER].blocks = views[MARKET].blocks
        self.views = torch.nn.ModuleDict(views)
        self.to(device).eval().requires_grad_(False)
        # Original inference methods retain their exact normalization and
        # decoding; source/tensor/contract validation occurs on this bundle.
        market = rr.ResidualRuntime.__new__(rr.ResidualRuntime)
        market.model = self.views[MARKET]
        market.normalization = self.domain_metadata[MARKET]["normalization"]
        market.device, market.body_dtype = torch.device(device), getattr(torch, payload["body_dtype"])
        worker = wr.WorkerCostRuntime.__new__(wr.WorkerCostRuntime)
        worker.model = self.views[WORKER]
        worker.normalization = self.domain_metadata[WORKER]["normalization"]
        worker.device, worker.generation = device, 1
        worker.binding = dict(normalization_digest=json_digest(worker.normalization))
        worker.profile = wr.profile(worker.model, device)
        worker.versions = tuple((id(value), value._version) for value in worker.model.parameters())
        self._market, self._worker = market, worker
        self._versions = tuple((id(value), value._version) for value in self.parameters())
        self._metadata_digest = json_digest(dict(bundle=self.metadata, domains=self.domain_metadata))
        self._configs = {name: copy.deepcopy(vars(view.config)) for name, view in self.views.items()}
        if sum(value.numel() for value in self.parameters()) != payload["unique_parameters"]:
            raise ValueError("resident parameter count differs")
        if self.views[MARKET].blocks is not self.views[WORKER].blocks:
            raise AssertionError("core modules are not shared")

    def check(self):
        if tuple((id(value), value._version) for value in self.parameters()) != self._versions:
            raise ValueError("weights changed inside immutable bank")
        if json_digest(dict(bundle=self.metadata, domains=self.domain_metadata)) != self._metadata_digest:
            raise ValueError("domain contract changed inside immutable bank")
        if any(vars(view.config) != self._configs[name] for name, view in self.views.items()):
            raise ValueError("model configuration changed")

    @torch.no_grad()
    def infer(self, domain, raw):
        self.check()
        if domain == MARKET:
            result = self._market(raw)
        elif domain == WORKER:
            result = self._worker.predict(raw)
        else:
            raise ValueError("unknown domain; no inferred schema conversion")
        self.check()
        return result


def materialize(args):
    torch.set_num_threads(args.cpu_threads)
    target = Path(args.output)
    if target.exists():
        raise FileExistsError(str(target))
    market, mb = read_bound(args.market, args.market_sha256)
    worker, wb = read_bound(args.worker, args.worker_sha256)
    payload = build_payload(market, worker, {MARKET: mb, WORKER: wb}, args.source)
    target.parent.mkdir(parents=True, exist_ok=True)
    temp = target.with_name(target.name + ".tmp." + str(os.getpid()))
    try:
        with open(temp, "xb") as stream:
            torch.save(payload, stream)
            stream.flush()
            os.fsync(stream.fileno())
        os.link(temp, target)
    finally:
        temp.unlink(missing_ok=True)
    report = dict(schema=SCHEMA, artifact=dict(path=str(target.resolve()), sha256=sha_file(target), bytes=target.stat().st_size),
                  sources=payload["sources"], source_artifacts={MARKET: mb, WORKER: wb},
                  unique_parameters=payload["unique_parameters"], core_parameters=payload["core_parameters"],
                  duplicate_core_elements_removed=payload["duplicate_core_elements_removed"],
                  tensor_bytes=payload["tensor_bytes"], tensor_manifest_digest=payload["tensor_manifest_digest"],
                  all_core_tensors_equal=True, core_tensors=len(payload["core"]),
                  changed_weight_elements=0, training_updates=0, numerical_qualification_pending=True,
                  authority="advisory_only", general_foundation_quality_established=False)
    with open(target.with_suffix(".materialization.json"), "x") as stream:
        json.dump(report, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps(report), flush=True)


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("market", "market-sha256", "worker", "worker-sha256", "source", "output"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--cpu-threads", type=int, default=2)
    materialize(parser.parse_args())
