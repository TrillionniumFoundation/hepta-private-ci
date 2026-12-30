"""Run the released CLI in isolation on packaged synthetic files and check all local receipts."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import tempfile
ROOT=Path(__file__).resolve().parent


def cli(*args):
    run=subprocess.run([sys.executable,'-I','-B',*map(str,args)],cwd=ROOT,capture_output=True,
                       text=True,timeout=90)
    if run.returncode:
        raise RuntimeError(run.stderr[-600:])
    return json.loads(run.stdout)


def check():
    with tempfile.TemporaryDirectory(dir=ROOT) as name:
        d=Path(name)
        a=cli('tone_stem.py','--input','demo/input.wav','--output',d/'from_input.wav')
        b=cli('tone_stem.py','--packet',4652985,'--output',d/'from_packet.wav')
        c=cli('tone_stem.py','--emit',d/'weights.npz')
        wave=(ROOT/'demo/resynth.wav').read_bytes()
        if not (a['packet_q24']==b['packet_q24']==4652985 and
                (d/'from_input.wav').read_bytes()==wave==(d/'from_packet.wav').read_bytes()):
            raise RuntimeError('CLI disagreement')
        weights_identical=(ROOT/'tone_weights.npz').read_bytes()==(d/'weights.npz').read_bytes()
    tests={}
    for script,ref in [('tone_eval.py','challenge_result.json'),('tone_bounds.py','bounds.json')]:
        got=cli(script)
        if got!=json.loads((ROOT/ref).read_bytes()):
            raise RuntimeError('inconsistent score '+script)
        tests[script]=sha256((ROOT/ref).read_bytes()).hexdigest()
    return dict(packet=a['packet_q24'],from_wave_and_packet=sha256(wave).hexdigest(),
                weights_byte_match=weights_identical,cli_regenerated=c['sha256'],matched_results=tests)


if __name__=='__main__':
    print(json.dumps(check(),sort_keys=True,indent=1))
