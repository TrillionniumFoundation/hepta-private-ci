"""Direct arm64 iOS device objects for the opt-in verified NEON scan profile."""
from hashlib import sha256
import json
from pathlib import Path
import struct
import tempfile

from .artifact_publication import publish_verified, verify_published, withdraw_own_link
from .hia_machine_aarch64_macho import write_macho_object
from .hia_scan_aarch64 import Object, MACOS, _identity, emit_scan_object
from .hia_scan_shape import need


IOS = "arm64-apple-ios16.0"
PROFILE = "hepta.hia.program.direct-ios-arm64-scan-neon.v1"


def digest(raw):
    return sha256(raw).hexdigest()


def identity():
    return digest(_identity().encode("ascii") + b"\0" + Path(__file__).read_bytes())


def emit_ios_object(program, *, foreign_buffer_exports):
    """Build for an iOS device and compare every byte against a macOS emission."""
    start = identity()
    ref = emit_scan_object(program, target=MACOS, foreign_buffer_exports=foreign_buffer_exports)
    proof = json.loads(ref.manifest)
    need(proof["implementation_sha256"] == _identity() and proof["target"] == MACOS, "reference identity")
    rows = [{"name": x["name"], "offset": x["offset"], "size": x["bytes"], "global": True}
            for x in proof["functions"]]
    body = b"".join(chunk for _, chunk in ref.functions)
    image = write_macho_object(body, rows, [], platform="ios")
    offset = 32 + 152
    version = struct.pack("<6I", 0x32, 24, 2, 16 << 16, 0, 0)
    need(ref.data[offset:offset + 24] == struct.pack("<6I", 0x32, 24, 1, 13 << 16, 0, 0)
         and image == ref.data[:offset] + version + ref.data[offset+24:]
         and start == identity(), "unexpected iOS load command or text")
    proof.update(schema=PROFILE, target=IOS, implementation_sha256=start, object_sha256=digest(image),
                 macos_object_sha256=digest(ref.data), simulator=False, native_execution_qualified=False)
    return Object(image, ref.functions, json.dumps(proof, sort_keys=True, separators=(",", ":")).encode())


def publish_ios_object(image, *, program, output, foreign_buffer_exports):
    """Publish only an exact re-emission at a new owned path."""
    need(type(image) is Object and type(image.data) is bytes and type(image.manifest) is bytes,
         "expected iOS object")
    checked = emit_ios_object(program, foreign_buffer_exports=foreign_buffer_exports)
    need(checked == image, "changed iOS product")
    report = json.loads(checked.manifest)
    path = Path(output).absolute()
    need(path.parent.is_dir() and path.parent.resolve(strict=True) == path.parent, "ordinary output directory")
    with tempfile.TemporaryDirectory(dir=path.parent) as td:
        source = Path(td) / "scan.o"
        source.write_bytes(checked.data)
        publish_verified(source, path, checked.data)
        try:
            need(report["implementation_sha256"] == identity(), "changed source")
            verify_published(source, path, checked.data)
        except BaseException:
            withdraw_own_link(source, path)
            raise
    return report
