"""Check the reported GPU output against the independently enumerated CPU table."""
from hashlib import sha256
import json
from pathlib import Path


def require(test):
    if not test:
        raise ValueError("mismatched margin comparison")


def compare(root):
    def get(name):
        return (root/f"mix_margin_{name}").read_bytes()
    report,pack,cpu = [json.loads(get(name+".json")) for name in ("receipt","pack","cpu")]
    old = json.loads((root/"margin_cpu.json").read_bytes())
    blob = get("device.json")
    gpu = json.loads(blob)
    require(report["artifact"]==dict(size=len(blob),sha256=sha256(blob).hexdigest()))
    require(report["id"]=="mix-margin-f6484b50-20261227-01" and report["outcome"]["provider_terminal_state"]=="succeeded")
    require(pack["source"]==sha256(get("device.py")).hexdigest() and report["source"]==pack["job"])
    require(report["stopped"] is True and report["release"]=="released" and not report["missing"])
    require(report["outcome"]["compute_succeeded"] is True and report["provider"]=="colab")
    require(report["request"]=="T4" and gpu["device"]=="Tesla T4" and gpu["cuda"])
    require(gpu["peak"]>0 and gpu["elapsed_ns"]>0 and report["job"] and not report["missing"])
    require(cpu["n"]==7**6 and old["input"]==pack["contrast"]==gpu["input"])
    require(pack["parent"]==json.loads((root/"margin_pack.json").read_bytes())["job"])
    require(gpu["table"]==old["summary"] and 0<gpu["scan_ns"]<gpu["elapsed_ns"])
    require(cpu["unordered"]==cpu["n"]*(cpu["n"]+1)//2)
    for k in ("n","unordered","panel","rows","passing","positive_rows","first"):
        require(gpu[k]==cpu[k])
    return dict(ordered_counts_equal=True,passing=cpu["passing"],total=cpu["unordered"])


if __name__=="__main__":
    print(json.dumps(compare(Path(__file__).resolve().parent),sort_keys=True))
