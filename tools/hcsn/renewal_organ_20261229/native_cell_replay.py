"""Cold restore of the Rust Cell experiments. No installed agents or external actions."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import native_replay as n
from native_replay import must

def verify(files,base):
    for key,expected in files.items():
        rel=Path(key)
        must(not rel.is_absolute() and '..' not in rel.parts,key)
        must(hashlib.sha256((base/rel).read_bytes()).hexdigest()==expected,key)

def build(source,work):
    receipt=n.restore(source,work)
    inputs=json.loads((ROOT/'rust_input_pins.json').read_bytes())
    verify(inputs,work)
    manifest=json.loads((ROOT/'av_cell_artifacts.json').read_bytes())
    verify(manifest,ROOT)
    for key in manifest:
        p=work/key
        must(not p.exists(),key)
        shutil.copyfile(ROOT/key,p)
    shutil.copyfile(ROOT/'av_cell.rs',work/'hepta-neuron/examples/av_cell.rs')
    (work/'tmp').mkdir()
    env=dict(os.environ,CARGO_NET_OFFLINE='true',CARGO_BUILD_JOBS='3',
             CARGO_TARGET_DIR=str(work/'target'),TMPDIR=str(work/'tmp'))
    cargo=shutil.which('cargo') or str(Path.home()/'.cargo/bin/cargo')
    examples=['av_cell','av_native']+[Path(k).stem for k in sorted(manifest) if k.endswith('.rs')]
    subprocess.run([cargo,'--offline','build','--locked','-p','codex-hepta-neuron',
        *(x for e in examples for x in ('--example',e))],cwd=work,env=env,check=True)
    verify(inputs,work)
    verify(manifest,work)
    return env,examples,receipt['objects']

def run(source,work):
    env,examples,num=build(source,work)
    out=work/'target/debug/examples'
    def script(*args):
        result=subprocess.run([sys.executable,'-B',*args],cwd=work,env=env,capture_output=True)
        if result.returncode:
            raise RuntimeError(result.stderr.decode('utf-8','replace')[-2800:])
        return json.loads(result.stdout)
    primary=script(ROOT/'av_cells.py',n.carrier(work),out/'av_native',out/'av_cell')
    reference=json.loads((ROOT/'results/av_cells.json').read_bytes())
    for d in (primary,reference):
        # Slab, timing and serialized journal sizes are not semantic evidence.
        must(d['metrics'].pop('journal_bytes')>0,'journal length')
    must(primary==reference,'primary')
    # The adapter accepts only subdirectories below the configured temporary root.
    env['TMPDIR']=str(work)
    secondary={}
    for name in ('cell_relaxed','ram','pending','queue','cancel'):
        program='av_'+name+'_check'
        measured=script(work/(program+'.py'))
        frozen=json.loads((work/(program+'.json')).read_bytes())
        must(measured.keys()==frozen.keys(),name)
        stable={k:v for k,v in frozen.items() if k.endswith('sha256') or
            k in ('processes','rotations','replay_inference_count','time_boundary','rotation_cases',
                   'cold_exact_rows','errors_without_writes','replay','calls','events','model_calls','within_batch_replayed','exact','correct','next_process_sequence')}
        must(all(measured[k]==v for k,v in stable.items()),name+' comparison')
        secondary[name]=stable
    return dict(objects=num,examples=examples,primary=primary,controls=secondary,external_actions=0)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('source',type=Path)
    parser.add_argument('work',type=Path)
    args=parser.parse_args()
    print(json.dumps(run(args.source.resolve(),args.work.resolve()),sort_keys=True,indent=2))
