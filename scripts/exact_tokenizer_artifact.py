"""Count complete UTF-8 bytes with the repository's qualified tokenizer artifact.

This is an artifact owner, not a CURRENT provider or a hosted-model identity.
The only admitted model is the explicitly pinned multilingual retrieval encoder.
No model aliases, external normalization, truncation, or padding are accepted.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import sys

_PINS_BYTES = Path(__file__).with_name("exact_tokenizer_pins.json").read_bytes()
if len(_PINS_BYTES) > 16 * 1024:
    raise ValueError("tokenizer pins exceed bound")
_PINS = json.loads(_PINS_BYTES)
if _PINS["schema"] != "hepta.exact-tokenizer-pins.v1":
    raise ValueError("unsupported tokenizer pins schema")
ARTIFACTS = _PINS["artifacts"]
MODEL = _PINS["model"]
REVISION = _PINS["revision"]
RUNTIME_FILES = _PINS["runtime_files"]

MAX_PAYLOAD_BYTES = 32 * 1024 * 1024
MAX_TOKENS = 4_000_000
VERSION = "0.22.1"
POLICY = {
    "input": "complete-strict-utf8",
    "external_normalization": "none",
    "truncation": "disabled",
    "padding": "disabled",
    "add_special_tokens": True,
    "encode_special_tokens": False,
}


class TokenizerArtifactError(ValueError):
    """The requested exact artifact or input could not be admitted."""


def canonical(value):
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")


def digest(value):
    return hashlib.sha256(value).hexdigest()


def read_pinned(path: Path, expected):
    """Admit actual bytes on one descriptor, including path/descriptor identity."""
    if not path.is_absolute() or any(p.is_symlink() for p in (path, *path.parents)):
        raise TokenizerArtifactError("artifact path is not an absolute physical path")
    before = path.lstat()
    if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
        raise TokenizerArtifactError("artifact is not an independent regular file")
    if before.st_size != expected["bytes"]:
        raise TokenizerArtifactError("artifact size mismatch")
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        opened = os.fstat(descriptor)
        identity = lambda s: (
            s.st_dev,
            s.st_ino,
            s.st_mode,
            s.st_nlink,
            s.st_size,
            s.st_mtime_ns,
            s.st_ctime_ns,
        )
        if identity(opened) != identity(before):
            raise TokenizerArtifactError("artifact changed while opening")
        with os.fdopen(descriptor, "rb", closefd=False) as source:
            payload = source.read(expected["bytes"] + 1)
        if identity(os.fstat(descriptor)) != identity(before) or identity(
            path.lstat()
        ) != identity(before):
            raise TokenizerArtifactError("artifact changed during read")
    finally:
        os.close(descriptor)
    if len(payload) != expected["bytes"] or digest(payload) != expected["sha256"]:
        raise TokenizerArtifactError("artifact bytes mismatch")
    return payload


def _encode_complete_payload(tokenizer, payload):
    if (
        not isinstance(payload, bytes)
        or not payload
        or len(payload) > MAX_PAYLOAD_BYTES
    ):
        raise TokenizerArtifactError("payload must contain 1..33554432 complete bytes")
    try:
        text = payload.decode("utf-8", errors="strict")
    except UnicodeDecodeError as error:
        raise TokenizerArtifactError("payload is not strict UTF-8") from error
    if tokenizer.truncation is not None or tokenizer.padding is not None:
        raise TokenizerArtifactError("tokenizer truncation or padding drifted")
    encoded = tokenizer.encode(text, add_special_tokens=True)
    if encoded.overflowing:
        raise TokenizerArtifactError("tokenizer produced a truncated overflow")
    if not 0 < len(encoded.ids) <= MAX_TOKENS:
        raise TokenizerArtifactError("exact token count outside 1..4000000")
    return encoded


class ExactTokenizerArtifactOwnerV1:
    """One immutable, explicitly selected tokenizer loaded from verified bytes."""

    def __init__(
        self, artifact_root: Path, runtime_root: Path, model: str, revision: str
    ):
        if sys.platform != "linux" or os.uname().machine != "x86_64":
            raise TokenizerArtifactError(
                "qualified tokenizer runtime requires Linux x86_64"
            )
        if model != MODEL or revision != REVISION:
            raise TokenizerArtifactError(
                "selected model has no qualified matching tokenizer artifact"
            )
        # Verify the complete wheel package before importing any of its Python/native code.
        runtime = {}
        sys.dont_write_bytecode = True
        for name, expected in RUNTIME_FILES.items():
            read_pinned(runtime_root / name, expected)
            runtime[name] = expected
        package_root = runtime_root / "tokenizers"
        unexpected = [
            p
            for p in package_root.rglob("*")
            if p.is_file()
            and (
                p.suffix in {".pyc", ".pyo"}
                or (
                    p.suffix in {".py", ".so"}
                    and str(p.relative_to(runtime_root)) not in RUNTIME_FILES
                )
            )
        ]
        if unexpected:
            raise TokenizerArtifactError("unexpected tokenizer runtime code")
        if "tokenizers" in sys.modules:
            loaded = Path(sys.modules["tokenizers"].__file__).absolute()
            if loaded != package_root / "__init__.py":
                raise TokenizerArtifactError(
                    "different tokenizer runtime already loaded"
                )
        else:
            sys.path.insert(0, str(runtime_root))
        import tokenizers

        if (
            tokenizers.__version__ != VERSION
            or Path(tokenizers.__file__).absolute() != package_root / "__init__.py"
        ):
            raise TokenizerArtifactError("tokenizer runtime identity mismatch")
        artifacts = {
            name: read_pinned(artifact_root / name, pin)
            for name, pin in ARTIFACTS.items()
        }
        specification = json.loads(artifacts["tokenizer.json"].decode("utf-8"))
        tokenizer = tokenizers.Tokenizer.from_str(
            artifacts["tokenizer.json"].decode("utf-8")
        )
        tokenizer.no_truncation()
        tokenizer.no_padding()
        tokenizer.encode_special_tokens = False
        self._tokenizer = tokenizer
        self._observation = {
            "schema": "hepta.exact-tokenizer-artifact-observation.v1",
            "model": {
                "repository": MODEL,
                "revision": REVISION,
                "role": "retrieval-encoder",
            },
            "runtime": {
                "package": "tokenizers",
                "version": VERSION,
                "files_digest": digest(canonical(runtime)),
                "producer_sha256": digest(Path(__file__).read_bytes()),
                "pins_sha256": digest(_PINS_BYTES),
            },
            "artifacts": ARTIFACTS,
            "policy": POLICY,
            "vocabulary_digest": digest(
                canonical(
                    {
                        "model": specification["model"],
                        "added_tokens": specification["added_tokens"],
                    }
                )
            ),
            "normalization_policy_digest": digest(
                canonical(
                    {
                        "normalizer": specification["normalizer"],
                        "pre_tokenizer": specification["pre_tokenizer"],
                        "post_processor": specification["post_processor"],
                        "decoder": specification["decoder"],
                        "policy": POLICY,
                    }
                )
            ),
            "hosted_model_binding": None,
            "current_authority": False,
        }
        self._observation_bytes = canonical(self._observation)
        self._identity = digest(
            b"hepta.exact-tokenizer-artifact-owner.v1\0" + self._observation_bytes
        )

    def observation(self):
        return json.loads(self._observation_bytes)

    def count_tokens(self, payload: bytes):
        encoded = _encode_complete_payload(self._tokenizer, payload)
        return {
            "schema": "hepta.exact-tokenizer-artifact-count.v1",
            "tokenizer_digest": self._identity,
            "payload_bytes": len(payload),
            "payload_sha256": digest(payload),
            "token_count": len(encoded.ids),
            "token_ids_sha256": digest(
                b"".join(value.to_bytes(4, "big") for value in encoded.ids)
            ),
        }


def main():
    # Bound this new helper's work, without changing any existing product test budget.
    import resource
    import signal

    resource.setrlimit(resource.RLIMIT_CPU, (15, 15))
    resource.setrlimit(resource.RLIMIT_AS, (1024 * 1024 * 1024, 1024 * 1024 * 1024))
    signal.alarm(30)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("inspect", "count"))
    parser.add_argument("--artifact-root", type=Path, required=True)
    parser.add_argument("--runtime-root", type=Path, required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--revision", required=True)
    args = parser.parse_args()
    owner = ExactTokenizerArtifactOwnerV1(
        args.artifact_root, args.runtime_root, args.model, args.revision
    )
    if args.operation == "inspect":
        output = {
            "tokenizer_digest": owner._identity,
            "observation": owner.observation(),
        }
    else:
        output = owner.count_tokens(sys.stdin.buffer.read(MAX_PAYLOAD_BYTES + 1))
    sys.stdout.buffer.write(canonical(output) + b"\n")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, RuntimeError) as error:
        print(
            json.dumps(
                {
                    "schema": "hepta.exact-tokenizer-artifact-error.v1",
                    "error": str(error),
                }
            ),
            file=sys.stderr,
        )
        raise SystemExit(1)
