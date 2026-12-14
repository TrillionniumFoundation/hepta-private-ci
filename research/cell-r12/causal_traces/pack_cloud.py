"""Freeze a minimal, credential-free standalone Kaggle source from tracked inputs."""
import argparse
import base64
import hashlib
import io
import json
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[3]
FILES = ["research/cell-r10/hia/kernel.py", "research/cell-r10/hia/input/upstream.json",
         "research/cell-r10/hia/input/hia_sources.zip"]
FILES += ["research/cell-r12/causal_traces/" + name for name in
          ("kernel.py", "verify.py", "built/results.json", "built/trace8.hepta",
           "built/pair_credit8.hepta", "built/bounded_step16.hepta")]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    archive = io.BytesIO()
    identities = {}
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as bundle:
        for name in FILES:
            data = (ROOT / name).read_bytes()
            identities[name] = hashlib.sha256(data).hexdigest()
            info = zipfile.ZipInfo(name, date_time=(2026, 12, 13, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            bundle.writestr(info, data)
    payload = base64.b64encode(archive.getvalue()).decode("ascii")
    source = """import base64,hashlib,io,json,pathlib,subprocess,sys,tempfile,zipfile
PAYLOAD = %r
IDENTITIES = %r
with tempfile.TemporaryDirectory(prefix='hepta-cell12-') as directory:
    root=pathlib.Path(directory)
    with zipfile.ZipFile(io.BytesIO(base64.b64decode(PAYLOAD))) as archive:
        assert set(archive.namelist())==set(IDENTITIES)
        for name,digest in IDENTITIES.items():
            data=archive.read(name)
            assert hashlib.sha256(data).hexdigest()==digest
            path=root/name
            assert path.resolve().is_relative_to(root)
            path.parent.mkdir(parents=True,exist_ok=True)
            path.write_bytes(data)
    receipt=root/'receipt.json'
    result=subprocess.run([sys.executable,str(root/'research/cell-r12/causal_traces/verify.py'),
                           '--receipt',str(receipt)],capture_output=True,text=True,timeout=180)
    report={'schema':'hepta.cell.r12.cloud.v1','returncode':result.returncode,
            'input_identities':IDENTITIES,'stdout':result.stdout,'stderr':result.stderr}
    if receipt.exists(): report['receipt']=json.loads(receipt.read_text())
    pathlib.Path('result.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\\n')
    if result.returncode: raise RuntimeError('native prefix validation failed')
""" % (payload, identities)
    args.output.write_text(source)
    print(json.dumps(dict(bytes=len(source.encode()), sha256=hashlib.sha256(source.encode()).hexdigest(),
                          inputs=identities), sort_keys=True))


if __name__ == "__main__":
    main()
