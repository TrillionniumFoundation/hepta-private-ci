"""Run the original compatibility equations against verified offline Git blob bytes."""
import importlib.util,sys
from pathlib import Path
from ..main_delta11_20261229.check import blob,check
from ..main_delta13_20261229.check import read

HERE=Path(__file__).resolve().parents[3]/"research/hcsn_main_delta17_20261229"
TASK="research/cell_system_review_20261229/moment_risk_v2/qualify_compatibility_v2.py"


def main(root,dest):
    s=read(HERE/"SOURCES.json")
    d=s["prior"]
    data={k:blob(root,d["dir"]+"/"+k,v) for k,v in d["files"].items()}
    check(len(data)==9,"V1 object set")
    for x in s["changes"]:
        blob(root,x["filename"],x["sha"])
    spec=importlib.util.spec_from_file_location("compatibility",root/TASK)
    m=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    check((m.COMMIT,m.DIRECTORY)==(d["rev"],d["dir"]),"tree")
    m.git_bytes=data.__getitem__
    dest.mkdir(exist_ok=False)
    sys.argv=[str(root/TASK),"--output-dir",str(dest)]
    m.main()


if __name__=="__main__":
    main(*map(Path,sys.argv[1:]))
