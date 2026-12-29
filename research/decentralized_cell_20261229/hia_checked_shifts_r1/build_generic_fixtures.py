"""Generate labeled fixtures with the unchanged installed producer only."""
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path("/home/qian/ce99-chain-r2-hia-checked-shifts-r1")
INSTALLED = Path("/home/qian/hepta-hia-release-e8e4620c-270d-r3/hepta")
sys.path.insert(0, str(INSTALLED))
from hepta import hia_program_native as producer
from hepta.hia_program import verify_program


def main():
    output = ROOT / "generated-fixtures-v3"
    output.mkdir(exist_ok=False)
    records = []
    for direction in ("shl", "shr"):
        dest = output / direction
        dest.mkdir()
        params = [{"name": "value", "type": "u64"}, {"name": "count", "type": "u64"}]
        doc = {"schema": "hepta.hia.program.v8", "module": "checked_shift_fixture",
            "functions": [{"name": "checked_shift", "params": params, "returns": ["u64"],
                "effects": ["trap"], "entry": "entry", "blocks": [{"id": "entry", "params": params,
                    "ops": [{"op": "int." + direction + ".checked", "args": ["value", "count"],
                             "attrs": {}, "out": [{"name": "answer", "type": "u64"}]}],
                    "term": {"op": "ret", "values": ["answer"]}}]}]}
        raw = json.dumps(doc, sort_keys=True, separators=(",", ":")).encode()
        (dest / "fixture.core.json").write_bytes(raw)
        checked = verify_program(raw)
        image = producer.emit_program_machine(checked)
        (dest / "fixture.o").write_bytes(image.object_bytes)
        commands = []
        build = producer.compile_program_machine(image, program=checked, output=dest / "fixture.so",
            linker="/usr/bin/x86_64-linux-gnu-ld.bfd", command_log=commands,
            parent_death_guard=True, timeout_seconds=30)
        (dest / "BUILD.json").write_text(json.dumps(build, indent=2, sort_keys=True) + "\n")
        (dest / "LINK_COMMANDS.json").write_text(json.dumps(commands, indent=2, sort_keys=True) + "\n")
        records.append({"direction": direction, "native_executed": False,
            "producer_implementation_sha256": image.implementation_sha256,
            "files": {f.name: hashlib.sha256(f.read_bytes()).hexdigest() for f in dest.iterdir()}})
    (output / "FIXTURE_IDENTITIES.json").write_text(json.dumps(records, indent=2) + "\n")
    print(json.dumps(records, sort_keys=True))


if __name__ == "__main__":
    main()
