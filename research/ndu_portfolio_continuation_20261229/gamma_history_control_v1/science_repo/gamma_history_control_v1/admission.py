"""Exact source/input admission; file identity is not arbitrary-memory attestation."""
import hashlib
import os
import stat
from gamma_phase_model_v1 import model as gamma
from categorical256_ndu_interval_v1 import interval_fixed as f, elementary as e
from fixed_law_multimodal_optimizer_v2 import control, evaluation, interval_math
from .profile import WEIGHTS_SHA, WEIGHTS_BYTES, WORDS, VERSION

PINS = (
    (gamma, 8913, "57d6c9b58dcc46cb85fdf6cc4fd6382ecff03c3d876d9a51ac9fb48c65f7f262"),
    (f, 4212, "f99a073a08fd2b35fac942d008ebfa62cce90dc4d5995d01c0904159839df3e9"),
    (e, 3933, "f7b3ee2ccd45cfd71f12338d345100568d93938ac29afe6e0225fb52d4e3aae0"),
    (control, 3459, "2ac5d5de051784f9405fb43178a02918a17363605bd4f2d35a2bf8eaa40f8595"),
    (interval_math, 3918, "ed905eb90563e7f15b605f0dc709e4afc988899b4400cd0dc72a595e20ca7f12"),
    (evaluation, 5709, "9ded5b812b12d923398a5ece04614e017b7c37bece111079dd795430a34472ff"),
)


def version(info):
    fields = (info.st_dev, info.st_ino, info.st_mode, info.st_size,
              info.st_mtime_ns, info.st_ctime_ns)
    if any(type(x) is not int or x.bit_length() > 128 for x in fields):
        raise ValueError("bounded file-version fields")
    return fields


def require_version(path, expected=None):
    if (type(path) is not str or not 1 <= len(path) <= 4096
            or not os.path.isabs(path) or os.path.realpath(path) != path):
        raise ValueError("canonical absolute file path required")
    info = os.lstat(path)
    if not stat.S_ISREG(info.st_mode):
        raise ValueError("canonical regular file required")
    current = version(info)
    if expected is not None and current != tuple(expected):
        raise ValueError("original file version changed")
    return current


def bounded_read(path, size, row):
    descriptor, primary = None, None
    try:
        before = require_version(path)
        row["path"], row["version_before"] = path, before
        flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC
        descriptor = os.open(path, flags)
        actual = os.fstat(descriptor)
        if version(actual) != before or not stat.S_ISREG(actual.st_mode) or actual.st_size != size:
            raise ValueError("opened regular-file version/size mismatch")
        pieces, count = [], 0
        while count <= size:
            part = os.read(descriptor, size + 1 - count)
            if not part:
                break
            pieces.append(part)
            count += len(part)
        raw = b"".join(pieces)
        row["raw"] = raw
        row["version_after"] = version(os.fstat(descriptor))
        if len(raw) != size or row["version_after"] != before:
            raise ValueError("exact file bytes/version changed during read")
        require_version(path, before)
        return raw
    except BaseException as error:
        primary = error
        raise
    finally:
        if descriptor is not None:
            try:
                os.close(descriptor)
            except BaseException as secondary:
                if primary is None:
                    raise
                try:
                    row["secondary_close"] = secondary
                except BaseException:
                    pass

def admit(weights_path, work, trace):
    work.take("source_and_profile_admission", 262144)
    if type(weights_path) is not str or not 1 <= len(weights_path) <= 4096:
        raise TypeError("bounded original weights filename required")
    if f.PROFILE_WORDS != WORDS or f.BITS != 256 or f.M != f.rational(9):
        raise ValueError("unchanged unit-step M9 profile required")
    if not (0 <= f.LAMBDA.lo < f.RHO.lo and 9 * f.BETA.hi < f.SCALE):
        raise ValueError("frozen monotone M9 parameter domain required")
    trace["source_reads"] = []
    for module, size, digest in PINS:
        row = dict(module=module.__name__, expected_size=size, expected_sha256=digest)
        trace["source_reads"].append(row)
        raw = bounded_read(module.__file__, size, row)
        row["actual_sha256"] = hashlib.sha256(raw).hexdigest()
        if row["actual_sha256"] != digest:
            raise ValueError("original runtime source identity mismatch")
        work.check()
    row = {"expected_size": WEIGHTS_BYTES, "expected_sha256": WEIGHTS_SHA}
    trace["weights_read"] = row
    raw = bounded_read(weights_path, WEIGHTS_BYTES, row)
    if hashlib.sha256(raw).hexdigest() != WEIGHTS_SHA:
        raise ValueError("original emission words mismatch")
    problem_id = hashlib.sha256((VERSION + ":" + WEIGHTS_SHA).encode("ascii")).hexdigest()
    trace["problem_id"] = problem_id
    work.check()
    return problem_id
