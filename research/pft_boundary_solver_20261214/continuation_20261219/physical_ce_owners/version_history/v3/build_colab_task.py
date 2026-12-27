"""Embed a SHA-bound bounded packet in the existing Colab code-file contract."""

import argparse
import base64
import json
from pathlib import Path

from wire import HERE, canonical, digest, freeze, regular_bytes, request_value, require, write_new


def build(packet, request_raw, owner, source, parts):
    request = request_value(request_raw)
    require(request["packets"][str(owner)] == {"sha256": digest(packet), "bytes": len(packet)}, "packet identity")
    require(set(parts) == {"wire.py", "owner_worker.py"}, "unexpected embedded source set")
    for name, text in parts.items():
        require(digest(text.encode()) == source["files"][name], "embedded source mismatch")
    prefix = ("import base64,hashlib,json,os,sys,types\n"
              "for _name in ('OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS'): os.environ[_name]='1'\n")
    code = prefix + "_parts=" + repr(parts) + "\n_hashes=" + repr({k: source["files"][k] for k in parts}) + "\n"
    code += ("for _file,_text in _parts.items():\n"
             " assert hashlib.sha256(_text.encode()).hexdigest()==_hashes[_file]\n"
             "for _name in ('wire','owner_worker'):\n"
             " _module=types.ModuleType(_name); _module.__file__=os.path.abspath(_name+'.py'); sys.modules[_name]=_module\n"
             " exec(compile(_parts[_name+'.py'],_module.__file__,'exec'),_module.__dict__)\n")
    encoded = base64.b64encode(packet).decode()
    code += "_packet=base64.b64decode(" + repr(encoded) + ",validate=True)\n"
    code += "_request=" + repr(request_raw) + "\n"
    code += ("_result=sys.modules['owner_worker'].evaluate(_packet,_request,_hashes)\n"
             "_entry=open(__file__,'rb').read()\n"
             "_result['launch_source_sha256']=hashlib.sha256(_entry).hexdigest()\n"
             "_result['launch_source_bytes']=len(_entry)\n"
             "_raw=sys.modules['wire'].canonical(_result)\n"
             "with open('OWNER_RESPONSE.json','xb') as _stream: _stream.write(_raw)\n"
             "print(json.dumps({'complete':True,'owner':_result['owner'],'round':_result['round'],"
             "'response_sha256':hashlib.sha256(_raw).hexdigest()},sort_keys=True))\n")
    raw = code.encode()
    require(len(raw) <= 262144, "Colab source cap exceeded; do not truncate or silently choose a smaller problem")
    return raw, {"schema": "pft.physical-ce.colab-submission.v1", "source_sha256": digest(raw),
                 "source_utf8_bytes": len(raw), "packet_bytes": len(packet),
                 "packet_base64_utf8_bytes": len(encoded), "request_bytes": len(request_raw),
                 "request_sha256": digest(request_raw), "owner": owner,
                 "transport": "packet embedded in normal code-file payload; no new upload API",
                 "execution_performed": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--owner", required=True, type=int, choices=(0, 1))
    for name in ("packet", "request", "request-sha256", "source-freeze-sha256", "out"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    source = freeze(args.source_freeze_sha256)
    request = regular_bytes(args.request, 32768)
    require(digest(request) == args.request_sha256
            and request_value(request)["source_freeze_sha256"] == args.source_freeze_sha256, "request source mismatch")
    parts = {name: regular_bytes(HERE / name, 262144).decode() for name in ("wire.py", "owner_worker.py")}
    code, receipt = build(regular_bytes(args.packet, 16777216), request, args.owner, source, parts)
    target = Path(args.out)
    require(target.is_absolute(), "absolute task source required")
    write_new(target, code)
    write_new(Path(str(target) + ".json"), canonical(receipt))
    print(json.dumps(receipt, sort_keys=True))


if __name__ == "__main__":
    main()
