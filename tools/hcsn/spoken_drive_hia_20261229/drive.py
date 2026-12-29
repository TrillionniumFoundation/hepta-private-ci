"""Native HIA readout from 40 squared distances to ten signed Q24 drives."""
import ctypes as C
from hashlib import sha256
from pathlib import Path
import struct
import sys

Q = 1 << 20
BOUND = 256 * (12*Q)**2
BIAS = 8 << 24
INPUT = struct.Struct("<40Q")
OUTPUT = struct.Struct("<10Q")
SENTINEL = b"\xa5" * OUTPUT.size
SOURCE = "dccf5c6e14606a869f4cc722957077b3a59b3921f2e201d999b7f8d6a71a6fb1"
ARTIFACT = "4b383e7c7ab3dd0978793705ea306f8b4bfa5ddba23fb1cfdfc0c3c816812ad9"
CORE = "f0753ac4e085248fe992476b5132a28d72e75b12e41a5383f0431e906036c828"


def need(test, reason):
    if not test:
        raise ValueError(reason)


def digest(data):
    return sha256(data).hexdigest()


def frame(distances):
    if type(distances) in (tuple, list):
        need(len(distances) == 40 and
             all(type(x) is int and 0 <= x < 2**64 for x in distances),
             "expected 40 unsigned integer distances")
        return INPUT.pack(*distances)
    try:
        view = memoryview(distances)
    except TypeError as err:
        raise ValueError("expected distances or signed int64 vector") from err
    # Matches the one-dimensional contiguous <i8 returned by native.Reader.distances.
    with view:
        little = view.format in ("<l", "<q") or (
            sys.byteorder == "little" and view.format in ("l", "q", "=q", "@q", "@l"))
        need(view.shape == (40,) and view.c_contiguous and view.itemsize == 8 and little,
             "expected a contiguous little-endian int64 vector of length 40")
        return view.tobytes()


class Reader:
    """Use a fresh directory, compile once, then call drives for each 40-row readout."""

    def __init__(self, directory):
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_core_api import build_core

        source = Path(__file__).with_name("drive.hepta").read_bytes()
        target = Path(directory).resolve() / "spoken_drive.so"
        need(digest(source) == SOURCE and not target.exists() and not target.is_symlink(),
             "source or destination")
        info = build_core(assemble_program(source), target, backend="native", kind="shared",
                          foreign_buffer_exports=(("distance_drives", INPUT.size),))
        need(info["ok"] and digest(target.read_bytes()) == info["artifact_sha256"] == ARTIFACT
             and info["core_sha256"] == CORE, "native artifact")
        self.info = {k: info[k] for k in ("target", "profile", "core_sha256", "artifact_sha256",
                                         "implementation_sha256", "artifact_bytes",
                                         "machine_text_bytes")}
        self.owner = C.CDLL(str(target))
        self.run = self.owner.distance_drives
        self.run.argtypes = (C.c_void_p, C.c_uint64) * 2
        self.run.restype = C.c_uint32

    def _call(self, buf, n=OUTPUT.size):
        need(type(buf) is bytes and 0 < len(buf) <= INPUT.size and
             type(n) is int and 0 < n <= OUTPUT.size, "allocated extent")
        out = C.create_string_buffer(SENTINEL[:n], n)
        rc = self.run(buf, len(buf), out, n)
        if rc:
            need(rc == 1 and out.raw == SENTINEL[:n], "rejection wrote output")
            return None
        codes = OUTPUT.unpack(out.raw)
        need(max(codes) <= 2*BIAS, "output range")
        return codes

    def codes(self, distances):
        """Return the ten offset words compatible with Cell event_step."""
        result = self._call(frame(distances))
        need(result is not None, "distance out of range")
        return result

    def drives(self, distances):
        """Return signed Q24 Python integers in digit order."""
        return tuple(v-BIAS for v in self.codes(distances))
