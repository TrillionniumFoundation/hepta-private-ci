"""Run independent processes for all published diagnostics and compare parsed JSON."""
from hashlib import sha256
from pathlib import Path
import subprocess,sys,json
ROOT=Path(__file__).resolve().parent


def main():
    identity={}
    for stem in ['track_proof','track_limits','track_score','fast_score','bridge_score']:
        raw=subprocess.check_output([sys.executable,'-I','-B',stem+'.py'],cwd=ROOT,timeout=180)
        previous=(ROOT/(stem+'.json')).read_bytes()
        if json.loads(raw)!=json.loads(previous):raise ArithmeticError(stem)
        identity[stem]=sha256(previous).hexdigest()
    return dict(comparisons=identity,program=sha256(Path(__file__).read_bytes()).hexdigest(),
                service_actions=0)


if __name__=='__main__':
    print(json.dumps(main(),sort_keys=True,indent=1))
