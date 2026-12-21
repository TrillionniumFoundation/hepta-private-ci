"""SOURCE ONLY. Explicit required imports and installed wheel provenance."""
import base64
import hashlib
import importlib
import importlib.metadata
from pathlib import Path

BASE_IMPORTS = ["torch","numpy","transformers","accelerate","bitsandbytes","huggingface_hub","tokenizers","safetensors","packaging","regex","omegaconf","yaml","sentencepiece","librosa","scipy","soundfile","kaldiio","torchaudio","torchaudio.compliance.kaldi","torchvision"]
FUNASR_IMPORTS = ["funasr","funasr.register","funasr.models.ctc.ctc","funasr.utils.datadir_writer","funasr.models.paraformer.search","funasr.train_utils.device_funcs","funasr.losses.label_smoothing_loss","funasr.metrics.compute_acc","funasr.utils.load_utils","funasr.utils.torch_function","funasr.utils.misc","funasr.frontends.wav_frontend","funasr.frontends.eend_ola_feature","funasr.tokenizer.sentencepiece_tokenizer","funasr.utils.fbank"]
MODULE_DISTRIBUTIONS = {"yaml": "PyYAML", "huggingface_hub": "huggingface-hub",
    "kaldi_native_fbank": "kaldi-native-fbank", "torch._C": "torch"}
API_BLOBS = {
    "transformers.quantizers.quantizer_bnb_4bit": "7fb9176c4673a009914600ae47068c22826739d2",
    "transformers.quantizers.base": "f2af16ab83a1036dc029fa34a24d09cc515e82a0",
    "transformers.integrations.bitsandbytes": "3973dc58c062bc9b1755a24c708e39e1ad4016ce",
    "transformers.modeling_utils": "f51a0c1f8d0eeaf5f0c86a6a8b8610e29c21564f",
    "accelerate.big_modeling": "e5d4ee52b3f210cc2fc433e44f3b5ec3a1625e78",
    "accelerate.utils.modeling": "651c427c1669a5ba0a1c36d88cdeca5be0a4d03f",
    "bitsandbytes.functional": "60948d5cfdbb39f6fd1ce5525ee06409420b63b8",
    "bitsandbytes.nn.modules": "d691a0f818ce350058586f2e06bd3a3808d8d200",
}

def require(ok, code):
    if not ok:
        raise ValueError(code)

def digest(path):
    b = Path(path).read_bytes()
    return {"bytes": len(b), "sha256": hashlib.sha256(b).hexdigest()}

def validate_target(target, wheels):
    target = Path(target).resolve(strict=True)
    dists = list(importlib.metadata.distributions(path=[str(target)]))
    def normalize(name):
        return name.lower().replace("_", "-")
    actual = {normalize(d.metadata["Name"]): d.version for d in dists}
    expected = {normalize(w["name"]): w["version"] for w in wheels}
    require(actual == expected and len(dists) == len(wheels), "exact_private_target_distributions")
    metadata = {}
    for dist in dists:
        metadata[dist.metadata["Name"]] = {"version": dist.version,
            "metadata_sha256": hashlib.sha256(dist.read_text("METADATA").encode()).hexdigest(),
            "requires_dist": dist.requires or []}
    return metadata

def module_identity(name):
    module = importlib.import_module(name)  # A required import exception propagates.
    path = Path(module.__file__).resolve(strict=True)
    root_name = name.split(".")[0]
    dist_name = MODULE_DISTRIBUTIONS.get(name, MODULE_DISTRIBUTIONS.get(root_name, root_name))
    dist = importlib.metadata.distribution(dist_name)
    matched = [f for f in dist.files or [] if Path(dist.locate_file(f)).resolve() == path]
    require(len(matched) == 1 and matched[0].hash is not None, "module_distribution_record_" + name)
    raw = path.read_bytes()
    expected = matched[0].hash
    require(expected.mode == "sha256", "module_record_hash_mode")
    encoded = base64.urlsafe_b64encode(hashlib.sha256(raw).digest()).decode().rstrip("=")
    require(encoded == expected.value, "module_record_bytes_" + name)
    return module, {"path": str(path), "distribution": dist_name, "version": dist.version,
                    "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def required_imports(target, wheels, expected_base, record):
    base = {name: importlib.metadata.version(name) for name in expected_base}
    require(base == expected_base, "fixed_base_distribution_versions")
    target_metadata = validate_target(target, wheels)
    modules, identities = {}, {}
    for name in BASE_IMPORTS + ["torch._C"] + FUNASR_IMPORTS:
        module, item = module_identity(name)
        modules[name], identities[name] = module, item
        record({"event": "required_import_passed", "module": name, **item})
    for name, blob in API_BLOBS.items():
        module, item = module_identity(name)
        raw = Path(module.__file__).read_bytes()
        actual = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        require(actual == blob, "fixed_upstream_API_blob_" + name)
        identities[name] = {**item, "git_blob_sha": actual}
    import funasr
    from packaging.requirements import Requirement
    unmet = []
    ordinary_requirements = []
    for wheel in wheels:
        if wheel["name"].lower() == "funasr":
            continue
        for text in importlib.metadata.requires(wheel["name"]) or []:
            requirement = Requirement(text)
            if requirement.marker and not requirement.marker.evaluate({"extra": ""}):
                continue
            version = importlib.metadata.version(requirement.name)
            require(version in requirement.specifier, "required_target_dependency_" + requirement.name)
            ordinary_requirements.append({"requirement": text, "observed_version": version})
    for text in importlib.metadata.requires("funasr") or []:
        requirement = Requirement(text)
        if requirement.marker and not requirement.marker.evaluate({"extra": ""}):
            continue
        try:
            version = importlib.metadata.version(requirement.name)
            satisfied = version in requirement.specifier
        except importlib.metadata.PackageNotFoundError:
            version, satisfied = None, False
        if not satisfied:
            unmet.append({"requirement": text, "observed_version": version})
    require(modules["funasr.utils.fbank"]._HAS_TORCHAUDIO is True,
            "predeclared_torchaudio_fbank_backend")
    report = {"base_distribution_versions": base, "fbank_backend": "torchaudio.compliance.kaldi",
              "target_wheel_metadata": target_metadata, "non_funasr_wheel_requirements": ordinary_requirements, "required_module_identities": identities,
              "funasr_import_errors": funasr.get_import_errors(),
              "unmet_global_funasr_distribution_requirements": unmet,
              "full_funasr_distribution_health_claimed": False,
              "required_imports_are_not_substituted_by_registry_checks": True}
    record({"event": "required_dependency_closure", **report})
    return modules, report

def verify_imported_files(report):
    for name, expected in report["required_module_identities"].items():
        require(digest(expected["path"]) == {k: expected[k] for k in ("bytes", "sha256")},
                "imported_module_changed_" + name)
