"""Build the declared private source archive and pin the small cloud entry."""
import argparse
import gzip
import hashlib
import io
import json
from pathlib import Path
import re
import tarfile

FILES = ("PROTOCOL_ZH.md", "PROTOCOL.json", "INPUT_REQUIREMENTS.json", "quadratic_readout.py",
         "input_gate.py", "test_quadratic_readout.py", "replay_identity.py", "execution_budget.py",
         "test_replay_identity.py", "run_diagnostic.py", "supervise_diagnostic.py",
         "test_execution_contract.py",
         "executor_20261230/EXECUTION_PLAN.json")
REQUEST_ID = "b949-quadratic-frozen-four-seed-20261230-v1"
PROTO_REL = "research/decentralized_cell_continual_20261229_b949/diagnostics/quadratic_lift_protocol"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    here = Path(__file__).resolve().parent
    args.output.mkdir(parents=True, exist_ok=True)
    entries = [("repo/"+PROTO_REL+"/"+name, (here/name).read_bytes()) for name in sorted(FILES)]
    manifest = dict(schema="hepta.quadratic-executor-source-inventory.v1", request_id=REQUEST_ID,
                    files=[dict(path=name, bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
                           for name, raw in entries])
    manifest_raw = (json.dumps(manifest, indent=2, sort_keys=True)+"\n").encode()
    entries.append(("EXECUTOR_MANIFEST.json", manifest_raw))
    archive_path = args.output / "quadratic_executor.tar.gz"
    with archive_path.open("xb") as target:
        with gzip.GzipFile(fileobj=target, mode="wb", filename="", mtime=0) as compressed:
            with tarfile.open(fileobj=compressed, mode="w") as archive:
                for name, raw in entries:
                    info = tarfile.TarInfo(name)
                    info.size, info.mode = len(raw), 0o600
                    archive.addfile(info, io.BytesIO(raw))
    raw = archive_path.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    entry = here / "cloud_entry.py"
    content = re.sub(r'^SOURCE_BYTES = .+$', "SOURCE_BYTES = "+str(len(raw)), entry.read_text(), flags=re.M)
    content = re.sub(r'^SOURCE_SHA256 = .+$', 'SOURCE_SHA256 = "'+digest+'"', content, flags=re.M)
    entry.write_text(content)
    (args.output / "EXECUTOR_MANIFEST.json").write_bytes(manifest_raw)
    receipt = dict(file=archive_path.name, bytes=len(raw), sha256=digest,
                   expanded_bytes=sum(len(data) for _, data in entries), member_count=len(entries),
                   cloud_entry_sha256=hashlib.sha256(entry.read_bytes()).hexdigest())
    (args.output / "PACKAGE.json").write_text(json.dumps(receipt, indent=2)+"\n")
    print(json.dumps(receipt))


if __name__ == "__main__":
    main()
