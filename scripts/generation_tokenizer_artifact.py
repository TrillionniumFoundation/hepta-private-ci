"""Run one explicitly admitted generation tokenizer offline.

The host supplies the manifest SHA and exact provider/model/revision. There is
no default model, download, encoder alias or inferred provider billing contract.
The supported profile counts one complete UTF-8 payload. The provider owner must
independently approve that profile before using its count as a provider budget.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import types

HELPER_SHA256 = "ee765db159a6b3f0d1ee8ad3cd291681963911e295fd3e1a77c04315422e11a7"
PINS_SHA256 = "edf1736e10d94e9718f0533aab6082fbedf266fb1684af16bde066342f3a683c"
RETRIEVAL_SHA256 = "2c3387be76557bd40970cec13153b3bbf80407865484b209e655e5e4729076b8"
VERSION = "0.22.1"
PROFILE = {
    "id": "hepta.generation.complete-utf8-payload.v1",
    "input": "complete-strict-utf8",
    "external_normalization": "none",
    "truncation": "disabled",
    "padding": "disabled",
    "add_special_tokens": True,
    "encode_special_tokens": False,
}
MAX_PAYLOAD_BYTES = 32 * 1024 * 1024
OBSERVE_FRAME = (1 << 32) - 1


def canonical(value):
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def strict_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate generation-tokenizer manifest field")
        result[key] = value
    return result


def parse_json(raw):
    return json.loads(
        raw.decode("utf-8", errors="strict"),
        object_pairs_hook=strict_object,
        parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite JSON")),
    )


def sha256_field(value):
    if (
        not isinstance(value, str)
        or len(value) != 64
        or value == "0" * 64
        or any(c not in "0123456789abcdef" for c in value)
    ):
        raise ValueError("invalid generation-tokenizer SHA256")
    return value


def physical_identity(value):
    return (
        value.st_dev,
        value.st_ino,
        value.st_mode,
        value.st_nlink,
        value.st_uid,
        value.st_gid,
        value.st_size,
        value.st_mtime_ns,
        value.st_ctime_ns,
    )


def physical_observation(path, maximum, expected_sha256=None):
    if not path.is_absolute() or any(p.is_symlink() for p in (path, *path.parents)):
        raise ValueError("generation-tokenizer input requires a physical absolute path")
    before = path.lstat()
    if (
        not stat.S_ISREG(before.st_mode)
        or before.st_nlink != 1
        or not 0 < before.st_size <= maximum
    ):
        raise ValueError("generation-tokenizer input is not a bounded independent file")
    with os.fdopen(
        os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb"
    ) as stream:
        opened = os.fstat(stream.fileno())
        if not stat.S_ISREG(opened.st_mode) or physical_identity(
            opened
        ) != physical_identity(before):
            raise ValueError("generation-tokenizer descriptor changed")
        raw = stream.read(maximum + 1)
        if physical_identity(os.fstat(stream.fileno())) != physical_identity(before):
            raise ValueError("generation-tokenizer input changed during read")
    if (
        physical_identity(path.lstat()) != physical_identity(before)
        or len(raw) != before.st_size
        or (
            expected_sha256 is not None and digest(raw) != sha256_field(expected_sha256)
        )
    ):
        raise ValueError("generation-tokenizer input pin mismatch")
    return raw, physical_identity(before)


def physical_bytes(path, maximum, expected_sha256):
    return physical_observation(path, maximum, sha256_field(expected_sha256))[0]


class PhysicalInputs:
    """Retain each actual complete input and verify it again before any result."""

    def __init__(self):
        self._files = {}

    def read(self, path, maximum, expected_sha256=None, expected_bytes=None):
        raw, identity = physical_observation(path, maximum, expected_sha256)
        if expected_bytes is not None and len(raw) != expected_bytes:
            raise ValueError("generation-tokenizer asset byte count mismatch")
        observed = (maximum, digest(raw), identity)
        if path in self._files and self._files[path] != observed:
            raise ValueError("generation-tokenizer input changed between observations")
        self._files[path] = observed
        return raw

    def verify(self):
        for path, (maximum, expected, identity) in self._files.items():
            _, current = physical_observation(path, maximum, expected)
            if current != identity:
                raise ValueError(
                    "generation-tokenizer input identity changed during execution"
                )


def qualified_helper(custody):
    path = Path(__file__).with_name("exact_tokenizer_artifact.py")
    source = custody.read(path, 128 * 1024, HELPER_SHA256)
    pins = custody.read(
        path.with_name("exact_tokenizer_pins.json"), 16 * 1024, PINS_SHA256
    )
    helper = types.ModuleType("hepta_generation_qualified_runtime_support")
    helper.__file__ = str(path)
    exec(compile(source, str(path), "exec"), helper.__dict__)
    if helper._PINS_BYTES != pins:
        raise ValueError("qualified runtime pins changed while loading")
    return helper


def admit_manifest(
    path, expected_sha256, provider_id, model, revision, profile_sha256, custody=None
):
    read = physical_bytes if custody is None else custody.read
    manifest = parse_json(read(path, 16 * 1024, expected_sha256))
    fields = {
        "schema",
        "role",
        "provider_id",
        "model",
        "repository",
        "revision",
        "architecture",
        "counting_profile",
        "vocabulary_sha256",
        "normalization_sha256",
        "assets",
    }
    if not isinstance(manifest, dict) or set(manifest) != fields:
        raise ValueError("exact generation-tokenizer manifest fields required")
    if (
        manifest["schema"] != "hepta.generation-tokenizer-artifact.v1"
        or manifest["role"] != "provider-generation"
        or canonical(manifest["counting_profile"]) != canonical(PROFILE)
        or digest(canonical(PROFILE)) != sha256_field(profile_sha256)
    ):
        raise ValueError("unadmitted generation-tokenizer role or counting profile")
    for key in ("provider_id", "model", "repository", "revision", "architecture"):
        value = manifest[key]
        if (
            not isinstance(value, str)
            or not 0 < len(value.encode()) <= 512
            or any(ord(c) < 32 or ord(c) == 127 for c in value)
        ):
            raise ValueError("invalid generation-tokenizer selection text")
    if (manifest["provider_id"], manifest["model"], manifest["revision"]) != (
        provider_id,
        model,
        revision,
    ):
        raise ValueError("generation-tokenizer does not match the actual selection")
    if len(revision) != 40 or any(c not in "0123456789abcdef" for c in revision):
        raise ValueError("generation-tokenizer requires an immutable source revision")
    architecture = manifest["architecture"]
    if not (
        architecture.endswith("ForCausalLM") or architecture == "GPT2LMHeadModel"
    ) or manifest["repository"].startswith("sentence-transformers/"):
        raise ValueError("an encoder cannot supply a generation-tokenizer identity")
    assets = manifest["assets"]
    required = {"config.json", "tokenizer.json", "tokenizer_config.json"}
    if (
        not isinstance(assets, dict)
        or not required <= set(assets)
        or not set(assets) <= required | {"special_tokens_map.json"}
    ):
        raise ValueError("generation-tokenizer asset inventory is incomplete")
    for pin in assets.values():
        if (
            not isinstance(pin, dict)
            or set(pin) != {"bytes", "sha256"}
            or type(pin["bytes"]) is not int
            or not 0 < pin["bytes"] <= 64 * 1024 * 1024
        ):
            raise ValueError("invalid generation-tokenizer asset pin")
        sha256_field(pin["sha256"])
    if assets["tokenizer.json"]["sha256"] == RETRIEVAL_SHA256:
        raise ValueError("the admitted MiniLM encoder is not a generation tokenizer")
    sha256_field(manifest["vocabulary_sha256"])
    sha256_field(manifest["normalization_sha256"])
    return manifest


def runtime_inventory(runtime_root, expected_files):
    package_root = runtime_root / "tokenizers"
    expected_directories = {
        str(parent)
        for name in expected_files
        for parent in Path(name).parents
        if str(parent) != "."
    }
    paths = [package_root, *package_root.rglob("*")]
    observed = {}
    for path in paths:
        name, information = str(path.relative_to(runtime_root)), path.lstat()
        if (
            (stat.S_ISDIR(information.st_mode) and name not in expected_directories)
            or (stat.S_ISREG(information.st_mode) and name not in expected_files)
            or not (
                stat.S_ISDIR(information.st_mode) or stat.S_ISREG(information.st_mode)
            )
        ):
            raise ValueError("unexpected generation-tokenizer runtime entry")
        observed[name] = physical_identity(information)
    if set(observed) != set(expected_files) | expected_directories:
        raise ValueError("incomplete generation-tokenizer runtime inventory")
    return observed


def load_runtime(helper, runtime_root, custody):
    if sys.platform != "linux" or os.uname().machine != "x86_64":
        raise ValueError("qualified generation-tokenizer engine requires Linux x86_64")
    for name, expected in helper.RUNTIME_FILES.items():
        custody.read(
            runtime_root / name,
            expected["bytes"],
            expected["sha256"],
            expected["bytes"],
        )
    package_root = runtime_root / "tokenizers"
    inventory = runtime_inventory(runtime_root, helper.RUNTIME_FILES)
    if any(
        name == "tokenizers" or name.startswith("tokenizers.") for name in sys.modules
    ):
        raise ValueError("generation-tokenizer requires a fresh isolated runtime")
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(runtime_root))
    import tokenizers

    if (
        tokenizers.__version__ != VERSION
        or Path(tokenizers.__file__).absolute() != package_root / "__init__.py"
    ):
        raise ValueError("generation-tokenizer engine identity mismatch")
    return tokenizers, inventory


class GenerationTokenizerArtifactOwnerV1:
    """Fixed generation assets; the host retains admission and CURRENT authority."""

    def __init__(
        self,
        artifact_root,
        runtime_root,
        manifest_path,
        manifest_sha256,
        provider_id,
        model,
        revision,
        profile_sha256,
    ):
        self._custody = PhysicalInputs()
        # The Rust host pins these exact producer bytes independently. The
        # complete file observation also prevents changes during this operation.
        producer = self._custody.read(Path(__file__), 128 * 1024)
        manifest = admit_manifest(
            manifest_path,
            manifest_sha256,
            provider_id,
            model,
            revision,
            profile_sha256,
            self._custody,
        )
        helper = qualified_helper(self._custody)
        artifacts = {
            name: self._custody.read(
                artifact_root / name, pin["bytes"], pin["sha256"], pin["bytes"]
            )
            for name, pin in manifest["assets"].items()
        }
        config = parse_json(artifacts["config.json"])
        specification = parse_json(artifacts["tokenizer.json"])
        tokenizer_config = parse_json(artifacts["tokenizer_config.json"])
        if (
            not isinstance(config, dict)
            or not isinstance(tokenizer_config, dict)
            or config.get("is_encoder_decoder") is True
            or config.get("architectures") != [manifest["architecture"]]
        ):
            raise ValueError(
                "actual model configuration is not the selected causal architecture"
            )
        vocabulary = digest(
            canonical(
                {
                    "model": specification["model"],
                    "added_tokens": specification["added_tokens"],
                }
            )
        )
        normalization = digest(
            canonical(
                {
                    key: specification[key]
                    for key in (
                        "normalizer",
                        "pre_tokenizer",
                        "post_processor",
                        "decoder",
                    )
                }
                | {"policy": PROFILE}
            )
        )
        if (
            vocabulary != manifest["vocabulary_sha256"]
            or normalization != manifest["normalization_sha256"]
        ):
            raise ValueError("generation vocabulary or normalization profile mismatch")
        runtime, self._runtime_inventory = load_runtime(
            helper, runtime_root, self._custody
        )
        self._runtime_root = runtime_root
        self._tokenizer = runtime.Tokenizer.from_str(
            artifacts["tokenizer.json"].decode("utf-8")
        )
        self._tokenizer.no_truncation()
        self._tokenizer.no_padding()
        self._tokenizer.encode_special_tokens = False
        self._helper = helper
        facts = {
            "manifest_sha256": manifest_sha256,
            "engine_files_sha256": digest(canonical(helper.RUNTIME_FILES)),
            "producer_sha256": digest(producer),
            "assets": manifest["assets"],
            "profile_sha256": profile_sha256,
        }
        owner_sha256 = digest(
            b"hepta.generation-tokenizer-owner.v1\0" + canonical(facts)
        )
        self._binding = {
            "schema": "hepta.generation-tokenizer-observation.v1",
            "provider_id": provider_id,
            "model": model,
            "revision": revision,
            "manifest_sha256": manifest_sha256,
            "profile_sha256": profile_sha256,
            "tokenizer_version": f"tokenizers/{VERSION};artifact-owner:{owner_sha256}",
            "tokenizer_binary_sha256": helper.RUNTIME_FILES[
                "tokenizers/tokenizers.abi3.so"
            ]["sha256"],
            "vocabulary_sha256": vocabulary,
            "normalization_sha256": normalization,
            "artifact_owner_sha256": owner_sha256,
        }

    def observation(self):
        self._verify_inputs()
        return json.loads(canonical(self._binding))

    def _verify_inputs(self):
        self._custody.verify()
        if (
            runtime_inventory(self._runtime_root, self._helper.RUNTIME_FILES)
            != self._runtime_inventory
        ):
            raise ValueError(
                "generation-tokenizer runtime population changed during execution"
            )

    def count_tokens(self, payload):
        self._verify_inputs()
        encoded = self._helper._encode_complete_payload(self._tokenizer, payload)
        result = {
            "schema": "hepta.generation-tokenizer-count.v1",
            "binding": json.loads(canonical(self._binding)),
            "payload_bytes": len(payload),
            "payload_sha256": digest(payload),
            "token_count": len(encoded.ids),
            "token_ids_sha256": digest(
                b"".join(i.to_bytes(4, "big") for i in encoded.ids)
            ),
        }
        self._verify_inputs()
        return result


def main():
    import resource
    import signal

    resource.setrlimit(resource.RLIMIT_CPU, (15, 15))
    resource.setrlimit(resource.RLIMIT_AS, (1024 * 1024 * 1024, 1024 * 1024 * 1024))
    signal.alarm(30)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("inspect", "count", "serve"))
    for name in ("artifact-root", "runtime-root", "manifest"):
        parser.add_argument("--" + name, type=Path, required=True)
    for name in (
        "manifest-sha256",
        "provider-id",
        "model",
        "revision",
        "profile-sha256",
    ):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    owner = GenerationTokenizerArtifactOwnerV1(
        args.artifact_root,
        args.runtime_root,
        args.manifest,
        args.manifest_sha256,
        args.provider_id,
        args.model,
        args.revision,
        args.profile_sha256,
    )
    if args.operation == "serve":
        serve(owner)
        return
    output = (
        owner.observation()
        if args.operation == "inspect"
        else owner.count_tokens(sys.stdin.buffer.read(MAX_PAYLOAD_BYTES + 1))
    )
    sys.stdout.buffer.write(canonical(output) + b"\n")


def serve(owner):
    """One preloaded owner; the original process-wide 30s/15 CPU/1GiB bounds stay."""

    def send(value):
        raw = canonical(value)
        if not 0 < len(raw) <= 16 * 1024 - 4:
            raise ValueError("generation-tokenizer response exceeds the framed bound")
        sys.stdout.buffer.write(len(raw).to_bytes(4, "big") + raw)
        sys.stdout.buffer.flush()

    send(owner.observation())
    while True:
        header = sys.stdin.buffer.read(4)
        if not header:
            return
        if len(header) != 4:
            raise ValueError("truncated generation-tokenizer request header")
        length = int.from_bytes(header, "big")
        if length == OBSERVE_FRAME:
            # A separate control frame rechecks all immutable inputs without
            # minting a new owner or renewing the fixed process limits.
            send(owner.observation())
            continue
        if not 0 < length <= MAX_PAYLOAD_BYTES:
            raise ValueError("invalid generation-tokenizer request frame length")
        payload = sys.stdin.buffer.read(length)
        if len(payload) != length:
            raise ValueError("truncated generation-tokenizer request payload")
        send(owner.count_tokens(payload))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, RuntimeError, KeyError, TypeError) as error:
        print(
            json.dumps(
                {"schema": "hepta.generation-tokenizer-error.v1", "error": str(error)}
            ),
            file=sys.stderr,
        )
        raise SystemExit(1)
