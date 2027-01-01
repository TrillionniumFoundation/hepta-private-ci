"""Pinned private import closure, original source identities checked before/after."""
import hashlib
import importlib
import os
from pathlib import Path
import stat
import sys
from owned_epoch_support import need, issue

PINS = {"research/ndu_completion_20261219/dynamic_joint_generation/full_input_bank_r383/frozen_input_bank.py":{"bytes":6591,"sha256":"61d1d5349cee4045236ee67979969592b8d4c4441b2604cf0161cb7f6fc59b98"},"research/ndu_completion_20261219/dynamic_joint_generation/full_input_bank_r383/input_bank_restore.py":{"bytes":7908,"sha256":"8fa65057462ccecece422659019d8cc1864df40a6b064771c490c50567b099d4"},"research/ndu_completion_20261219/dynamic_joint_generation/full_input_bank_r383/context_input_bank.py":{"bytes":30949,"sha256":"cbbcbe9afaa1965f316deaa1e800e142b28f24e6392323e637d0a4c0e065ab17"},"research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/context_stream.py":{"bytes":12478,"sha256":"6de4820634392621a6a8192baaa65345174ee99865b89622f62bfbd8411021f1"},"research/ndu_portfolio_continuation_20261229/natural_inputs/text_models.py":{"bytes":2994,"sha256":"a2f3f7593ef6db19eb5e5da38350c163e1d6111eb28fdd8ff3ddebe044b5d699"},"research/ndu_portfolio_continuation_20261229/natural_inputs/image_reconstruction/image_models.py":{"bytes":5773,"sha256":"69cf56194a6272859d07ff8c460075314b20516fe29ccf5694d9f36bfb9b73fa"},"research/ndu_portfolio_continuation_20261229/natural_inputs/speech_reconstruction/speech_models.py":{"bytes":4981,"sha256":"704a024374942aacacaeaa26940291b6e363a587f12d8748d9052ae25317a344"},"tools/hcsn/direct_stem_20261227/upstream/config.py":{"bytes":4854,"sha256":"82686f883b18754989cf09ed63f972168576a2bf2967073e4793eeb0f4da909e"},"tools/hcsn/direct_stem_20261227/upstream/model.py":{"bytes":13012,"sha256":"3e9df1af745713b8f974836a91a2ef3c7a95ead66229235cc796e9143de1b8e3"},"research/ndu_completion_20261219/dynamic_joint_generation/memory_generation_handoff_v2/raw32_generation_handoff.py":{"bytes":30381,"sha256":"3c8b57b06e01deff097d3d40d8bc9b82e29ede025579125e45e1f73f22fe9269"},"research/ndu_completion_20261219/dynamic_joint_generation/memory_generation_handoff_v2/memory_generation_live.py":{"bytes":11714,"sha256":"10aa78b6110b80e0d9a8545aa5dae6e767eedf731cae681278de088c99e3ee8c"}}
NATURAL = "research/ndu_portfolio_continuation_20261229/natural_inputs"
BANK = "research/ndu_completion_20261219/dynamic_joint_generation/full_input_bank_r383"
GEN = "research/ndu_completion_20261219/dynamic_joint_generation/memory_generation_handoff_v2"
MODULES = {
    "text_models": NATURAL+"/text_models.py",
    "context_stream": NATURAL+"/global_ndu_training_round_v1/context_stream.py",
    "image_models": NATURAL+"/image_reconstruction/image_models.py",
    "speech_models": NATURAL+"/speech_reconstruction/speech_models.py",
    "frozen_input_bank": BANK+"/frozen_input_bank.py",
    "input_bank_restore": BANK+"/input_bank_restore.py",
    "context_input_bank": BANK+"/context_input_bank.py",
    "raw32_generation_handoff": GEN+"/raw32_generation_handoff.py",
    "memory_generation_live": GEN+"/memory_generation_live.py",
}


def _metadata(s):
    return tuple(getattr(s, n) for n in
        ("st_dev", "st_ino", "st_mode", "st_uid", "st_gid", "st_nlink",
         "st_size", "st_mtime_ns", "st_ctime_ns"))


def snapshot(repo, meter, retained, label):
    """No atime equality claim. No write or mutable code object is accepted."""
    result = retained.setdefault("source_"+label, {})
    errors = retained.setdefault("source_errors", [])
    for name, pin in PINS.items():
        fd = None
        primary = None
        try:
            path = repo/name
            parent = path.parent
            while parent != repo:
                need(not parent.is_symlink(), "no source-parent symlink")
                parent = parent.parent
            first = path.lstat()
            need(stat.S_ISREG(first.st_mode) and first.st_size == pin["bytes"],
                 "fixed regular original dependency")
            fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
            need(_metadata(os.fstat(fd)) == _metadata(first), "source opened identity")
            def read():
                pieces, left = [], pin["bytes"]+1
                while left:
                    chunk = os.read(fd, left)
                    if not chunk:
                        break
                    pieces.append(chunk); left -= len(chunk)
                return b"".join(pieces)
            raw = meter.perform(label, "source-read:"+name,
                {"source_read_bytes": pin["bytes"]}, read)
            need(len(raw) == pin["bytes"], "source exact length")
            sha = meter.perform(label, "source-hash:"+name,
                {"source_hash_bytes": len(raw)}, lambda: hashlib.sha256(raw).hexdigest())
            need(sha == pin["sha256"] and _metadata(os.fstat(fd)) == _metadata(first)
                 and _metadata(path.lstat()) == _metadata(first), "source byte/stat identity")
            result[name] = dict(bytes=len(raw), sha256=sha, metadata=_metadata(first))
        except BaseException as error:
            primary = error
            errors.append(dict(label=label, path=name, error=issue(error)))
        finally:
            if fd is not None:
                try:
                    os.close(fd)
                except BaseException as error:
                    errors.append(dict(label=label, path=name, close_error=issue(error)))
                    if primary is None:
                        primary = error
        if primary is not None:
            raise primary
    return result


def load_program(repo, meter, retained):
    repo = Path(repo).resolve(strict=True)
    need(repo.is_dir(), "existing isolated pinned source root")
    snapshot(repo, meter, retained, "OPENING")
    for relative in dict.fromkeys(str(Path(v).parent) for v in MODULES.values()):
        sys.path.insert(0, str(repo/relative))
    result = {}
    for name, relative in MODULES.items():
        old = sys.modules.get(name)
        if old is not None:
            need(Path(old.__file__).resolve() == repo/relative, "no alien cached module")
        module = importlib.import_module(name)
        need(Path(module.__file__).resolve() == repo/relative, "exact loaded dependency")
        result[name] = module
    return repo, result

_TYPE_PAIR = None
_TYPE_ROOT = None


def stem_types(repo, modules):
    global _TYPE_PAIR, _TYPE_ROOT
    if _TYPE_PAIR is None:
        need("natural_text_frozen_hcsn" not in sys.modules, "fresh owned type loader")
        _TYPE_PAIR = modules["image_models"].pinned_types(repo)
        _TYPE_ROOT = repo
    need(_TYPE_ROOT == repo and type(_TYPE_PAIR) is tuple and len(_TYPE_PAIR) == 2,
         "one pinned shared code family, never shared parameter objects")
    for leaf in ("config", "model"):
        module = sys.modules["natural_text_frozen_hcsn."+leaf]
        need(Path(module.__file__).resolve() ==
             repo/("tools/hcsn/direct_stem_20261227/upstream/"+leaf+".py"),
             "exact retained upstream type source")
    return _TYPE_PAIR
