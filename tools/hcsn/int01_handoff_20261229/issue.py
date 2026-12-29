"""Build a reviewable single-file job. No execution outside the local interpreter."""
import argparse
import base64
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from capture import HERE,OUT,require,digest,evidence,fixture

UPSTREAM='e1a1f48364d34bff7d273d05292ec8b96446bf51eeaa35510ab0a80d33c84c61'
PROBE='308c39e361e3ab3553d20f8f3787ce874504ba0c8d9a5b7ac62abf9971b3f72f'


def material(repo,source):
    rs=(source/'codex-rs/hepta-neuron/src/temporal_trace_v2.rs').read_bytes()
    probe=(repo/'tools/hcsn/int01_native_20261229/probe.rs').read_bytes()
    require(digest(rs)==UPSTREAM and digest(probe)==PROBE,'original Rust sources')
    kernel=rs.decode()
    receiver=probe.decode()
    constants=kernel[kernel.index('const H:'):kernel.index('/// Implicit-Euler')].rstrip()
    integrate=kernel[kernel.index('fn integrate_q61('):kernel.index('#[cfg(test)]')].rstrip()
    decode=receiver[receiver.index('        let mut states ='):receiver.index('        Some((states,')].rstrip()
    code=(HERE/'receiver.rs').read_text().replace('__UPSTREAM_CONSTANTS__',constants)
    code=code.replace('__UPSTREAM_INTEGRATE__',integrate).replace('__PROBE_DECODING__',decode)
    frames=evidence(repo)
    good=b''.join(response for _,response in fixture(repo).values())
    pins=dict(rust_sha256=digest(code.encode()),frames_sha256=digest(frames),committed_sha256=digest(good),
              capture_sha256=digest((OUT/'CAPTURE.json').read_bytes()),integrate_sha256=digest(integrate.encode()),
              decode_sha256=digest(decode.encode()))
    script=(HERE/'desktop.py').read_text().replace('__RECEIVER__',repr(code))
    script=script.replace('__FRAMES__',repr(base64.b64encode(frames).decode())).replace('__PINS__',repr(pins))
    compile(script,'desktop-standalone','exec')
    require(len(script.encode())<90000,'job budget')
    return script.encode(),pins


if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('repo',type=Path)
    a.add_argument('source',type=Path)
    a.add_argument('output',type=Path)
    args=a.parse_args()
    script,pins=material(args.repo,args.source)
    args.output.write_bytes(script)
    print(digest(script),len(script),pins)
