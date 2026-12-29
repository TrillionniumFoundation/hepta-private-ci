"""Fixed natural8 direct-edit pilot contract; restored provenance is external.

CInitial contains saved C-return words. It does not authenticate a public Python
object. The unified successful-47 loader and root's separately frozen input
authorization must validate the complete original archive before run_pilot.
"""
from dataclasses import dataclass
from fractions import Fraction as Q
from hashlib import sha256
import math
import re
import struct
from natural400_bank import Observations

PROFILE = "natural400.static8.single-image792.direct-head.v1"
C_SOURCE = "700b399fcf9d99fb59ea0511bba01151e2c8014869a3c1c7495e08627997caec"
C_ENVIRONMENT = "f4dad2ad7e3b1de61b7ce9aef7555621c2d16a2bc007bed6ec3e885c5a4250f1"
DIRECT_SOURCE = "5bc548a3238a68e143c56f5447f04a3f851fcab91481053e317ac910a05b09bf"
BANK = "c7fab5b1b86aef45aa2cadd047f01e097899abeaa6365f806007fc6fb88898fc"
INDICES = tuple(range(8, 16))
ROW, MODE, OFFSET = 0, 1, 792
GUARD = Q(1, 1024)
METRIC = (Q(1),) * 17
CE_IMPROVEMENT = Q(1, 10**12)
BASELINE_TOLERANCE = Q(1, 10**12)
STATIC_CE_NDU_TOLERANCE = Q(2, 10**12)

def digest(value):
    if type(value) is not str or re.fullmatch("[0-9a-f]{64}", value) is None:
        raise ValueError("Complete SHA256 identity required")
    return value

def point(word):
    if type(word) is not bytes or len(word) != 8:
        raise TypeError("One original little-endian F64 word required")
    value = struct.unpack("<d", word)[0]
    if not math.isfinite(value):
        raise ValueError("Finite retained objective word required")
    return Q.from_float(value)

def word(value):
    if type(value) is not float or not math.isfinite(value):
        raise TypeError("An actual finite Python F64 return is required")
    return struct.pack("<d", value)

@dataclass(frozen=True)
class CInitial:
    qualification_source_manifest: str
    qualification_science_manifest: str
    qualification_outer_archive: str
    root_binding_sha256: str
    environment_lock_sha256: str
    owner_identity: str
    input_owner_identity: str
    head_owner_identity: str
    kernel_identity: str
    observations_identity: str
    packet_identities: tuple
    readout_f64le: bytes
    payload_sha256: tuple
    gross_qualities: tuple
    external_ce_f64le: bytes
    recursive_ndu_f64le: bytes
    source_capture_names: tuple

    def validate(self):
        for name in ("qualification_source_manifest", "qualification_science_manifest",
                     "qualification_outer_archive", "root_binding_sha256",
                     "environment_lock_sha256", "owner_identity", "input_owner_identity",
                     "head_owner_identity", "kernel_identity", "observations_identity"):
            digest(getattr(self, name))
        if (self.qualification_source_manifest != C_SOURCE
                or self.environment_lock_sha256 != C_ENVIRONMENT):
            raise ValueError("The exact successful C source/environment is required")
        if type(self.packet_identities) is not tuple or len(self.packet_identities) != 8:
            raise ValueError("All eight original training packet identities are required")
        for value in self.packet_identities: digest(value)
        if type(self.readout_f64le) is not bytes or len(self.readout_f64le) != 8*16*8:
            raise ValueError("All eight original readout rows are required")
        values = struct.unpack("<128d", self.readout_f64le)
        if not all(math.isfinite(x) for x in values):
            raise ValueError("Original readout contains a nonfinite value")
        if type(self.payload_sha256) is not tuple or len(self.payload_sha256) != 8:
            raise ValueError("All eight complete original emission identities are required")
        for row in self.payload_sha256:
            if type(row) is not tuple or len(row) != 4:
                raise ValueError("Four original modalities per training row")
            for value in row: digest(value)
        if (type(self.gross_qualities) is not tuple or len(self.gross_qualities) != 8
                or any(type(x) is not Q or not 0 <= x <= 1 for x in self.gross_qualities)):
            raise ValueError("Eight exact original hard qualities are required")
        point(self.external_ce_f64le); point(self.recursive_ndu_f64le)
        if (type(self.source_capture_names) is not tuple or len(self.source_capture_names) != 5
                or any(type(x) is not str or not x or len(x) > 160 for x in self.source_capture_names)):
            raise ValueError("Original train observations/tree/emissions/hard-scores/objective capture names required")
        return self

    def identity(self):
        self.validate()
        values = tuple((name, getattr(self, name)) for name in self.__dataclass_fields__)
        return sha256((PROFILE + repr(values)).encode("utf-8")).hexdigest()

def check_observations(batch, baseline):
    if type(batch) is not Observations:
        raise TypeError("Actual original-bank Observations required")
    baseline.validate(); batch.validate()
    if (batch.split != "train" or batch.indices != INDICES
            or batch.identity != baseline.observations_identity
            or tuple(p.identity for p in batch.packets) != baseline.packet_identities):
        raise ValueError("Exact complete C training observations required; eval is excluded")
    if OFFSET not in batch.packets[ROW].memories[MODE].missing:
        raise ValueError("The fixed image coordinate is not observation-admitted missing")
    return {"observations_identity": batch.identity, "indices": batch.indices,
            "packet_identities": baseline.packet_identities, "selected_row": ROW,
            "bank_index": INDICES[ROW], "mode": MODE, "offset": OFFSET,
            "missing_from_input_only": True}
