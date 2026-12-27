"""Check the reported GPU output against the independently enumerated CPU table."""
from hashlib import sha256
import json
from pathlib import Path


def require(test):
    if not test:
        raise ValueError("mismatched margin comparison")


def compare(root):
    def get(name):
        return (root/f"margin_{name}").read_bytes()
    report,pack,cpu = [json.loads(get(name+".json")) for name in ("receipt","pack","cpu")]
    blob = get("device.json")
    gpu = json.loads(blob)
    require(report["artifact"]==dict(size=len(blob),sha256=sha256(blob).hexdigest()))
    require(pack["source"]==sha256(get("device.py")).hexdigest() and report["source"]==pack["job"])
    require(report["stopped"] is True and report["release"]=="released" and not report["missing"])
    require(report["outcome"]["compute_succeeded"] is True and report["provider"]=="colab")
    require(report["request"]=="T4" and gpu["device"]=="Tesla T4" and gpu["cuda"])
    require(gpu["peak"]>0 and gpu["elapsed_ns"]>0 and gpu["positions"]==pack["examples"])
    require(cpu["input"]==pack["input"] and gpu["configs"]==7**6)
    for k in ("input","summary","moves","mask","configs","positions"):
        require(gpu[k]==cpu[k])
    return dict(decisions=gpu["positions"]*gpu["configs"],moves=gpu["moves"],
                sites=len(pack["rows"]),matched=True)


if __name__=="__main__":
    print(json.dumps(compare(Path(__file__).resolve().parent),sort_keys=True))
