"""Build a bounded, deterministic Colab source from frozen public proofs."""

import argparse
import ast
import base64
import hashlib
import io
import json
from pathlib import Path
import textwrap
import zipfile


def digest(data):
    return hashlib.sha256(data).hexdigest()


def independent_appendices(markdown):
    result = {}
    for label, name in [("A", "independent_rouche.py"), ("B", "independent_interval.py")]:
        marker = "## 附录 " + label
        section = markdown.split(marker, 1)[1].split("\n## ", 1)[0]
        lines = section.splitlines()
        start = next(i for i, line in enumerate(lines) if line.startswith("    "))
        block = []
        for line in lines[start:]:
            if line.startswith("    "):
                block.append(line[4:])
            elif not line.strip():
                block.append("")
            else:
                break
        source = "\n".join(block).rstrip() + "\n"
        ast.parse(source, filename=name)
        result[name] = source.encode()
    return result


def prepare(source_root, destination):
    source_root = source_root.resolve()
    destination.mkdir(parents=True, exist_ok=True)
    manifest_data = (source_root / "TRANSIENT_MANIFEST.json").read_bytes()
    manifest = json.loads(manifest_data)
    files = {"TRANSIENT_MANIFEST.json": manifest_data}
    for name, expected in manifest["files"].items():
        data = (source_root / name).read_bytes()
        if digest(data) != expected["sha256"] or len(data) != expected["bytes"]:
            raise ValueError("Frozen input identity differs: " + name)
        files[name] = data
    files.update(independent_appendices(files["INDEPENDENT_REVIEW.md"].decode()))
    inputs = {name: {"sha256": digest(data), "bytes": len(data)} for name, data in sorted(files.items())}
    files["CLOUD_INPUTS.json"] = (json.dumps(inputs, indent=2, sort_keys=True) + "\n").encode()
    archive = io.BytesIO()
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as output:
        for name, data in sorted(files.items()):
            item = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            item.compress_type = zipfile.ZIP_DEFLATED
            item.external_attr = 0o100644 << 16
            output.writestr(item, data)
    payload = archive.getvalue()
    wrapper = textwrap.dedent('''\
        import base64,hashlib,io,json,os,platform,subprocess,sys,time,zipfile
        from pathlib import Path
        os.umask(0o077)
        os.environ.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',PYTHONDONTWRITEBYTECODE='1')
        started=time.perf_counter()
        data=base64.b64decode(PAYLOAD_LITERAL)
        assert hashlib.sha256(data).hexdigest()==PAYLOAD_SHA_LITERAL
        root=Path.cwd()/'math_payload'
        root.mkdir()
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            for member in archive.infolist():
                path=Path(member.filename)
                assert len(path.parts)==1 and not path.is_absolute() and '..' not in path.parts
                (root/path).write_bytes(archive.read(member))
        inputs=json.loads((root/'CLOUD_INPUTS.json').read_text())
        for name,expected in inputs.items():
            value=(root/name).read_bytes()
            assert len(value)==expected['bytes'] and hashlib.sha256(value).hexdigest()==expected['sha256']
        import numpy,scipy,mpmath
        commands=[['verify_regenerative.py','--output','cloud_stationary.json'],['verify_transient.py','--output','cloud_transient.json'],['independent_rouche.py'],['independent_interval.py']]
        records=[]
        for index,args in enumerate(commands):
            step_start=time.perf_counter()
            try:
                child=subprocess.run([sys.executable]+args,cwd=root,env=os.environ.copy(),capture_output=True,text=True,timeout=130)
                stdout,stderr,returncode,timed_out=child.stdout,child.stderr,child.returncode,False
            except subprocess.TimeoutExpired as failure:
                stdout=failure.stdout or '';stderr=failure.stderr or ''
                if isinstance(stdout,bytes):stdout=stdout.decode('utf-8',errors='replace')
                if isinstance(stderr,bytes):stderr=stderr.decode('utf-8',errors='replace')
                returncode,timed_out=124,True
            (root/('step_%02d_stdout.txt'%index)).write_text(stdout)
            (root/('step_%02d_stderr.txt'%index)).write_text(stderr)
            records.append({'program':args[0],'argv':args,'returncode':returncode,'timed_out':timed_out,'elapsed_seconds':time.perf_counter()-step_start})
            print('MATH_STEP',json.dumps(records[-1],sort_keys=True),flush=True)
        receipt={'scope':'Colab mathematical reproduction; no training or downstream-quality claim','payload_sha256':PAYLOAD_SHA_LITERAL,'input_files':inputs,'commands':records,'all_checks_passed':all(row['returncode']==0 for row in records),'elapsed_seconds':time.perf_counter()-started,'versions':{'python':platform.python_version(),'numpy':numpy.__version__,'scipy':scipy.__version__,'mpmath':mpmath.__version__},'machine_architecture':platform.machine()}
        outputs={}
        for path in sorted(root.iterdir()):
            if path.name.startswith('cloud_') or path.name.startswith('step_'):
                value=path.read_bytes();outputs[path.name]={'bytes':len(value),'sha256':hashlib.sha256(value).hexdigest()}
        receipt['outputs']=outputs
        (root/'MATH_RUN_RECEIPT.json').write_text(json.dumps(receipt,indent=2,sort_keys=True)+'\\n')
        artifact=Path.cwd()/'hcsn_math_validation.zip'
        with zipfile.ZipFile(artifact,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as result:
            for name in sorted(outputs):result.write(root/name,name)
            result.write(root/'MATH_RUN_RECEIPT.json','MATH_RUN_RECEIPT.json')
        value=artifact.read_bytes()
        print('MATH_ARTIFACT',json.dumps({'name':artifact.name,'bytes':len(value),'sha256':hashlib.sha256(value).hexdigest(),'all_checks_passed':receipt['all_checks_passed']},sort_keys=True),flush=True)
    ''').replace("PAYLOAD_LITERAL", repr(base64.b64encode(payload).decode())).replace("PAYLOAD_SHA_LITERAL", repr(digest(payload)))
    ast.parse(wrapper, filename="run_math_validation.py")
    wrapper_bytes = wrapper.encode()
    if len(wrapper_bytes) > 256 * 1024:
        raise ValueError("Source exceeds the official Colab source bound")
    (destination / "math_inputs.zip").write_bytes(payload)
    (destination / "run_math_validation.py").write_bytes(wrapper_bytes)
    preparation = {
        "scope": "Prepared scientific source; this file alone does not establish a cloud run",
        "source_commit": "4660e4a4d2229ae422e7733ff7ee7e2573f31dec",
        "payload": {"name": "math_inputs.zip", "bytes": len(payload), "sha256": digest(payload)},
        "source": {"name": "run_math_validation.py", "bytes": len(wrapper_bytes), "sha256": digest(wrapper_bytes)},
        "inputs": inputs,
        "independent_code_provenance": "Unmodified indented programs from appendices A and B of INDEPENDENT_REVIEW.md",
    }
    (destination / "PREPARATION.json").write_text(json.dumps(preparation, indent=2, sort_keys=True) + "\n")
    return preparation


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    prepared = prepare(args.source_root, args.output)
    print(json.dumps({"source": prepared["source"], "payload": prepared["payload"]}, indent=2))
