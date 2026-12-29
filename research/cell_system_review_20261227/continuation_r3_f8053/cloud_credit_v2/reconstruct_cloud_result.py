"""Verify/reconstruct all 57 collected cloud files from immutable Git inputs.

No model execution, network operation, credential access, or scientific rerun.
"""
from pathlib import Path, PurePosixPath
import argparse, ast, base64, gzip, hashlib, json
V1_SHA="adbbeb45a19a5175a0239cdcb995d2ffb74629b0d2d554221b4ee5dbb0a1b960"
RAW_SHA="9dc2c9d217baa2c3aaa6b1a38a55ef25f8f1efef95982139536509b923e84846"
ARTIFACT_SHA="c32b81837c753d7f8e901ae7aedc345668a9f3c5774a12dcd7c22ff3e63379d2"
def sha(data):
    return hashlib.sha256(data).hexdigest()
def decoded_map(raw):
    data=json.loads(raw)
    assert isinstance(data,dict)
    result={}
    for name,value in data.items():
        path=PurePosixPath(name)
        assert not path.is_absolute() and ".." not in path.parts and path.as_posix()==name
        result[name]=base64.b64decode(value,validate=True)
    return result
def verify(baseline, delta, output=None):
    raw=(baseline/"cloud_native_credit_v1.py").read_bytes()
    assert sha(raw)==V1_SHA
    constants={}
    for node in ast.parse(raw).body:
        if isinstance(node,ast.Assign) and len(node.targets)==1 and isinstance(node.targets[0],ast.Name):
            if node.targets[0].id in ("BUNDLE","EXPECTED"):
                constants[node.targets[0].id]=ast.literal_eval(node.value)
    bundle=gzip.decompress(base64.b64decode(constants["BUNDLE"],validate=True))
    assert sha(bundle)==constants["EXPECTED"]
    contents=decoded_map(bundle)
    assert len(contents)==30
    binary_raw=(baseline/"raw_io/requests_outputs.json.gz").read_bytes()
    assert sha(binary_raw)==RAW_SHA
    binary=decoded_map(gzip.decompress(binary_raw))
    assert len(binary)==18 and all(PurePosixPath(name).name==name and name.endswith(".bin") for name in binary)
    assert sum(map(len,binary.values()))==8803280
    contents.update({"qualification/"+name:data for name,data in binary.items()})
    metadata=json.loads((delta/"ARTIFACT_METADATA.json").read_bytes())
    missing=set(metadata["files"])-set(contents)
    assert len(missing)==9 and not (set(contents)-set(metadata["files"]))
    for name in missing:
        path=PurePosixPath(name)
        assert not path.is_absolute() and ".." not in path.parts and path.as_posix()==name
        contents[name]=(delta/"cloud"/name).read_bytes()
    for name,data in contents.items():
        entry=metadata["files"][name]
        assert len(data)==entry["bytes"] and sha(data)==entry["sha256"],name
    packed=json.dumps({name:base64.b64encode(data).decode() for name,data in contents.items()},
                      sort_keys=True,separators=(",",":")).encode()
    assert sha(packed)==metadata["archive_sha256"]
    result=dict(metadata)
    result["archive_gzip_base64"]=base64.b64encode(gzip.compress(packed,mtime=0)).decode()
    artifact=(json.dumps(result,sort_keys=True)+"\n").encode()
    reconstructed_sha=sha(artifact)
    # Compression-library differences can change gzip bytes without changing
    # any original content. Always distinguish the two verified identities.
    report={"schema":"hepta.cloud-credit.portable-reconstruction.v1","passed":True,
            "files_verified":len(contents),"frozen_payload_files":30,"exact_binary_files":18,
            "cloud_delta_files":len(missing),"raw_binary_bytes":8803280,
            "archive_sha256":sha(packed),"expected_artifact_sha256":ARTIFACT_SHA,
            "reconstructed_artifact_sha256":reconstructed_sha,
            "outer_artifact_byte_identity":reconstructed_sha==ARTIFACT_SHA,
            "reconstructed_artifact_bytes":len(artifact),"model_executions":0}
    if output is not None:
        output.mkdir(parents=True,exist_ok=False)
        for name,data in contents.items():
            target=output/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(data)
        (output/"RECONSTRUCTION_RESULT.json").write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")
        (output/"reconstructed_portable_result.json").write_bytes(artifact)
    return report
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--baseline",type=Path,required=True)
    parser.add_argument("--delta",type=Path,required=True)
    parser.add_argument("--output",type=Path)
    args=parser.parse_args()
    print(json.dumps(verify(args.baseline,args.delta,args.output),sort_keys=True))
if __name__=="__main__":
    main()
