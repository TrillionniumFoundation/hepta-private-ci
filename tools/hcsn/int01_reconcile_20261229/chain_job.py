"""Re-run the reachable histories with overflow checks and the original Rust gate."""
import argparse
import base64
import json
import os
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from edge_job import OUT,need,sha,source
from witness import branches


def package(repo,later):
    constants,integral,gate=source(repo,later)
    rust=(HERE/'chain.rs').read_text().replace('__SOURCE__',constants+'\n'+integral).replace('__GATE__',gate)
    cases=json.loads((OUT/'WITNESS.json').read_text())
    need(cases==list(branches()),'exact decision sequence')
    frames=b''.join(bytes.fromhex(r['request']+r['response']) for r in cases)
    answers=b''.join(bytes.fromhex(r['response']) for r in cases)
    expected=[32,16,16,8,7,2]
    pins=dict(rust_sha256=sha(rust.encode()),frames_sha256=sha(frames),committed_sha256=sha(answers),
              integrate_sha256=sha(integral.encode()),gate_sha256=sha(gate.encode()))
    runner=(repo/'tools/hcsn/int01_handoff_20261229/desktop.py').read_bytes()
    need(sha(runner)=='87fdbe19371c192b5229f7bec6dae6302343c25c72a195ff4efd15aa4296b327','driver')
    script=runner.decode().replace('__RECEIVER__',repr(rust)).replace('__FRAMES__',repr(base64.b64encode(frames)))
    script=script.replace('__PINS__',repr(pins)).replace('fields[:9]','fields[:6]').replace('fields)!=10','fields)!=7')
    script=script.replace('[12,15,1,1,2304,1536,768,84,48]',repr(expected))
    compile(script,'reachable histories','exec')
    raw=script.encode()
    return raw,dict(pins,script=sha(raw),bytes=len(raw),counts=expected)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    for name in ('repo','later','output'):
        cli.add_argument(name,type=Path)
    a=cli.parse_args()
    script,meta=package(a.repo,a.later)
    os.umask(0o077)
    with a.output.open('xb') as f:
        f.write(script)
    print(json.dumps(meta,indent=2,sort_keys=True))
