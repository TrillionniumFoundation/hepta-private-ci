"""Collect pinned official wheel metadata without importing or installing packages."""
import argparse
from email.parser import BytesParser
import hashlib
import json
from pathlib import Path
import platform
import sysconfig
import time
import urllib.request
import zipfile

WHEELS = [
 {"name":"cffi","version":"2.0.0",
  "filename":"cffi-2.0.0-cp314-cp314-manylinux2014_x86_64.manylinux_2_17_x86_64.whl",
  "url":"https://files.pythonhosted.org/packages/47/d9/d83e293854571c877a92da46fdec39158f8d7e68da75bf73581225d28e90/cffi-2.0.0-cp314-cp314-manylinux2014_x86_64.manylinux_2_17_x86_64.whl",
  "sha256":"afb8db5439b81cf9c9d0c80404b60c3cc9c3add93e114dcae767f1477cb53775"},
 {"name":"pycparser","version":"2.23","filename":"pycparser-2.23-py3-none-any.whl",
  "url":"https://files.pythonhosted.org/packages/a0/e3/59cd50310fc9b59512193629e1984c1f95e5c8ae6e5d8c69532ccc65a7fe/pycparser-2.23-py3-none-any.whl",
  "sha256":"e5c6e8d3fbad53479cab09ac03729e0a9faf2bee3db8208a550daf5af81a5934"}
]

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--root",type=Path,required=True)
    parser.add_argument("--expected-tool-sha256",required=True)
    args=parser.parse_args()
    own=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    if own!=args.expected_tool_sha256: raise ValueError("tool hash mismatch")
    args.root.mkdir(parents=True,exist_ok=False)
    started=time.perf_counter()
    record={"schema":"hcsn.exact-latent-socp.environment-materials.v2",
            "tool_sha256":own,"package_imports":False,"package_installation":False,"solver_calls":0,
            "python":platform.python_version(),"platform":platform.platform(),
            "soabi":sysconfig.get_config_var("SOABI"),
            "py_gil_disabled":sysconfig.get_config_var("Py_GIL_DISABLED"),"wheels":[]}
    try:
        for specification in WHEELS:
            tick=time.perf_counter()
            with urllib.request.urlopen(specification["url"],timeout=60) as response:
                data=response.read(2_000_001)
            if len(data)>2_000_000: raise ValueError("unexpected wheel size")
            path=args.root/specification["filename"]
            with path.open("xb") as handle: handle.write(data)
            actual=hashlib.sha256(data).hexdigest()
            if actual!=specification["sha256"]: raise ValueError("pinned wheel mismatch")
            wheel_record={**specification,"bytes":len(data),"download_seconds":time.perf_counter()-tick}
            with zipfile.ZipFile(path) as archive:
                prefix=specification["name"]+"-"+specification["version"]+".dist-info/"
                for member in ("METADATA","WHEEL"):
                    raw=archive.read(prefix+member)
                    filename=specification["name"]+"_"+specification["version"].replace(".","_")+"_"+member+".txt"
                    with (args.root/filename).open("xb") as handle: handle.write(raw)
                    wheel_record[member.lower()]={"file":filename,"bytes":len(raw),
                                                "sha256":hashlib.sha256(raw).hexdigest(),
                                                "text":raw.decode("utf-8")}
                parsed=BytesParser().parsebytes(archive.read(prefix+"METADATA"))
                wheel_record["requires_dist"]=parsed.get_all("Requires-Dist") or []
                wheel_record["requires_python"]=parsed["Requires-Python"]
                wheel_record["wheel_members"]=[{"path":item.filename,"bytes":item.file_size}
                                              for item in archive.infolist() if not item.is_dir()]
            record["wheels"].append(wheel_record)
        record["status"]="metadata_collected"
    except Exception as error:
        record.update({"status":"collection_failed","exception_type":type(error).__name__,"reason":str(error)})
    record["wall_seconds"]=time.perf_counter()-started
    (args.root/"MATERIALS_V2.json").write_text(json.dumps(record,indent=2)+"\n")
    print(json.dumps({"status":record["status"],"root":str(args.root),"wheels":len(record["wheels"]),
                      "wall_seconds":record["wall_seconds"],"solver_calls":0}))
    return 0 if record["status"]=="metadata_collected" else 1

if __name__=="__main__": raise SystemExit(main())
