"""Assemble pinned, self-contained cloud source from a verified checkout."""
import hashlib
import json
from pathlib import Path
import sys


def assemble(inputs, sources, panel, worker, common):
    def digest(s):
        return hashlib.sha256(s.encode()).hexdigest()
    check = {k:digest(v) for k,v in sources.items()}
    if check!=inputs["dependencies"] or digest(panel)!=inputs["panel_sha256"] or (
            digest(worker)!=inputs["worker_sha256"]):
        raise ValueError("bundle source mismatch")
    # JSON string literals give one byte representation independent of the
    # order of files in a checkout. The embedded sources are not installed.
    files = {"frozen/"+k:v for k,v in sources.items()}
    files.update({"frozen/__init__.py":"","trace_gap_panel.py":panel,"trace_gap_forward.py":worker})
    if {n:digest(v) for n,v in common.items()}!=inputs["common"]:
        raise ValueError("paired source mismatch")
    files.update(common)
    encode = lambda v:json.dumps(v,ensure_ascii=True,sort_keys=True,separators=(",",":"))
    return ("import json,sys,tempfile,os\nfrom pathlib import Path\n"
            "os.environ.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1')\n"
            "with tempfile.TemporaryDirectory() as working:\n"
            "    files="+encode(files)+"\n"
            "    for name,source in files.items():\n"
            "        p=Path(working)/name\n"
            "        p.parent.mkdir(parents=True,exist_ok=True)\n"
            "        p.write_bytes(source.encode())\n"
            "    sys.path.insert(0,working)\n"
            "    from trace_gap_forward import main\n"
            "    main("+encode(inputs)+")\n")


if __name__=="__main__":
    root = Path(sys.argv[1])
    read = lambda n:Path(n).read_bytes().decode()
    pins = json.loads(read("trace_gap_lock.json"))
    bundle = assemble(pins,{k:read(root/k) for k in pins["dependencies"]},
                      read("trace_gap_panel.py"),read("trace_gap_forward.py"),
                      {n:read(n) for n in pins["common"]})
    compile(bundle,"trace_gap_t4.py","exec")
    with Path(sys.argv[2]).open("xb") as out:
        out.write(bundle.encode())
    print(len(bundle),hashlib.sha256(bundle.encode()).hexdigest())
