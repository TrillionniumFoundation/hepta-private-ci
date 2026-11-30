"""Assemble the standalone Torch experiment from the existing verified GPU fixture."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import time


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("data",type=Path)
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    base=Path(__file__).resolve().parent
    with tempfile.TemporaryDirectory() as temp:
        source=Path(temp)/"original.py"
        start=time.perf_counter()
        subprocess.run(["node",str(base.parent/"bit_channel"/"make_fixture.cjs"),str(args.data),str(source)],check=True)
        _,marker,tail=source.read_text().rpartition("\nmain(json.loads(r'''")
        if not marker or not tail.endswith("'''))\n"):
            raise ValueError("Unexpected original fixture format")
        raw=tail[:-len("'''))\n")]
        payload=json.loads(raw)
        assert len(payload["train"])==40 and len(payload["test"])==40
        meta={"id":"BasicMotions.original_bit_channel.make_fixture",
              "payload_sha256":hashlib.sha256(raw.encode("utf-8")).hexdigest(),
              "cpu_source_decode_receiver_tables_and_fixture_seconds":time.perf_counter()-start,
              "stored_numeric_significant_digits":12}
        program=(base/"gpu_squared.py").read_text()
        args.output.write_text(program+"\nmain(json.loads(r'''"+raw+"'''),"+repr(meta)+")\n")
        print(json.dumps(meta,sort_keys=True))


if __name__=="__main__":
    main()
