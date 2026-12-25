"""New 3.14 caller for fixed R2 artifacts; the old loader is never modified."""
import ctypes as C
import hashlib
import json
import os
from pathlib import Path
import sys

import numpy as np

from numeric import Profile, feature_storage, require

SCIENCE = "569457c6228035d18fb0c4bfd80e0d13538eab03"
R2_FREEZE = "bdbb9c93e789c5ae5ae465008a1376d464c769b52636553ebedc259be39171cd"
PINS = {
    "MANIFEST.json": "70a845fa8d5b973d73a1a69d07bd44de5566e637c0f2a6025949dfbbd55b18c0",
    "RESULT.json": "fc3206736ce11ca4cbb281a7099ffa4032a2bfd21ccc901c48826291bac28812",
    "audit/AUDIT.json": "dbb9923fd5128af0ad5f19f5f89a16dcbe007fb350df5b580d12e7aebc95f150",
}
TERMINAL_SHA = "d0466bed44574e19c1c3202d08b18efbc40fb404994bf2472eb99b9cf80741e3"
EXPORT = "ndu_raw_f64_actor96x3"


def file_identity(path):
    path = Path(path)
    require(path.is_file() and not path.is_symlink(), "Regular immutable file required")
    raw = path.read_bytes()
    return raw, dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


class QualifiedProfile:
    """Relocate saved artifacts by bytes; preserve the original execution provenance."""
    def __init__(self, audit_root, terminal_path, seed):
        require(seed in (1103, 2207, 3301), "Old pre-confidence seed only")
        self.root, self.checked = Path(audit_root).resolve(), {}
        pinned = {}
        for name, expected in PINS.items():
            path = self.root / name
            raw, actual = file_identity(path)
            require(actual["sha256"] == expected, "Actual saved-audit gate identity")
            self.checked[str(path)] = actual
            pinned[name] = json.loads(raw)
        terminal_path = Path(terminal_path).resolve()
        raw, actual = file_identity(terminal_path)
        require(actual["sha256"] == TERMINAL_SHA, "True HeptaRuntime saved-audit terminal identity")
        self.checked[str(terminal_path)] = actual
        envelope = json.loads(raw)
        terminal = json.loads(next(v["text"] for v in envelope["content"] if v["type"] == "text"))
        require(terminal["state"] == "succeeded" and terminal["exit_code"] == 0
                and terminal["output_complete"] and terminal["output_durable"]
                and terminal["terminal_publication_confirmed"] and not terminal["timed_out"],
                "The independent audit needs an actual complete successful upstream terminal")
        outer, audit = pinned["RESULT.json"], pinned["audit/AUDIT.json"]
        require(outer["passed"] and outer["output_complete"] and outer["actual_popen_wait_return"] == 0
                and outer["journal_errors"] == [] and outer["journal_close_confirmed"]
                and outer["descendant_cleanup"]["final_waitid"] == "ECHILD"
                and outer["descendant_cleanup"]["observed"] == []
                and audit["passed"] and audit["publication"] == SCIENCE
                and audit["source_freeze_sha256"] == R2_FREEZE
                and audit["counts"]["calls_verified"] == 32236, "Closed R2 saved-result qualification")
        self.manifest = pinned["MANIFEST.json"]["files"]
        prefix = f"bundle/run/qualification/stages/build_actor_pre_{seed}_confidence/inner"
        self.build = self.root / prefix
        leaf = json.loads(self.read(prefix + "/MANIFEST.json"))
        require("MANIFEST.json" not in leaf, "Build manifest excludes itself")
        for name, value in leaf.items():
            require("/" not in name and name not in (".", ".."), "Flat fixed build")
            self.read(prefix + "/" + name)
            require(self.checked[str(self.build / name)] == value, "Build leaf manifest identity")
        built = json.loads(self.read(prefix + "/RESULT.json"))
        require(built["passed"] and built["exit_code"] == 0 and built["build_api_calls"] == 2
                and built["source_freeze_sha256"] == R2_FREEZE
                and built["target"]["id"] == f"actor_pre_{seed}_confidence"
                and built["target"]["export"] == EXPORT, "Exactly the qualified fixed actor build")
        raw_profile = self.read(prefix + "/profile.json")
        profile_sha = hashlib.sha256(raw_profile).hexdigest()
        require(built["target"]["profile_identity"] == self.checked[str(self.build / "profile.json")],
                "Profile must equal the one embedded in this native artifact")
        receipt = json.loads(self.read(prefix + "/shared.receipt.json"))
        require(receipt["ok"] and receipt["claims"]["direct_machine_code"]
                and receipt["exports"] == [EXPORT]
                and receipt["foreign_buffer_exports"] == [[EXPORT, 768]]
                and receipt["artifact_sha256"] == self.checked[str(self.build / "vector.so")]["sha256"],
                "Exact shared artifact and synchronous borrowed-buffer ABI")
        self.profile = Profile(json.loads(raw_profile), profile_sha, seed)
        self.binding = dict(profile_sha256=profile_sha, artifact=self.checked[str(self.build / "vector.so")],
            build_manifest=self.checked[str(self.build / "MANIFEST.json")],
            saved_audit_sha256=PINS["audit/AUDIT.json"], science_publication=SCIENCE,
            new_caller_environment=True, original_build_environment_unchanged=True)

    def read(self, relative):
        require(relative in self.manifest, "Only an exact saved-audit member may be consumed")
        path = self.root / relative
        raw, actual = file_identity(path)
        require(actual == self.manifest[relative], "Qualified member bytes changed")
        self.checked[str(path)] = actual
        return raw

    def unchanged(self):
        require(all(file_identity(path)[1] == value for path, value in self.checked.items()),
                "Qualified source/profile/artifact changed during this worker")


class NativeActor:
    def __init__(self, qualified):
        require(isinstance(qualified, QualifiedProfile) and sys.byteorder == "little"
                and C.sizeof(C.c_void_p) == C.sizeof(C.c_long) == C.sizeof(C.c_uint64) == 8,
                "New checked Linux LP64 caller")
        qualified.unchanged()
        self.qualified = qualified
        self.library = C.CDLL(str(qualified.build / "vector.so"), mode=os.RTLD_LOCAL | os.RTLD_NOW)
        self.function = getattr(self.library, EXPORT)
        self.function.argtypes = [C.c_void_p, C.c_uint64, C.c_void_p, C.c_uint64]
        self.function.restype = C.c_uint64
        self.last_call = None

    def scores(self, x):
        feature_storage(x)
        output = np.full(3, 0x5A5A5A5A5A5A5A5A, dtype="<i8")
        require(output.flags.c_contiguous and output.strides == (8,) and output.nbytes == 24
                and not np.shares_memory(x, output), "Distinct live source and mutable output arrays")
        before, untouched = x.tobytes(), output.tobytes()
        self.last_call = dict(phase="attempted", source_hex=before.hex(), output_before_hex=untouched.hex())
        # x and output (and their bases) remain strongly referenced throughout this synchronous call.
        returned = int(self.function(C.c_void_p(x.ctypes.data), 768, C.c_void_p(output.ctypes.data), 24))
        after = output.tobytes()
        self.last_call.update(phase="returned", returned_u64=returned, abi_status=returned >> 32,
                              core_status=returned & 0xFFFFFFFF, output_after_hex=after.hex())
        require(x.tobytes() == before, "Borrowed read-only source changed")
        require(0 <= returned < 1 << 64, "Complete unsigned 64-bit return")
        if returned:
            require(after == untouched, "Refusal changed output bytes")
            return returned, None
        return 0, tuple(int(v) for v in output)
