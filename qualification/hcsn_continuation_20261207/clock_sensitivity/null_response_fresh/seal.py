"""Seal existing heads and code without importing the new-data generator."""
import argparse
from datetime import datetime,timezone
import json
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(HERE))
from study_v2 import check_protocol,sha,write


def run(output,trained):
    check_protocol(HERE/'fresh_v2/PROTOCOL.json')
    prior=json.loads((trained/'HEAD_SEAL.json').read_text())
    if any(sha(trained/n)!=s for n,s in prior['sha256'].items()):raise ValueError('changed original head seal')
    start=json.loads((trained/'START.json').read_text())
    pins=dict(start['source_sha256'])
    for n,s in pins.items():
        if sha(HERE/n)!=s:raise ValueError('changed original source')
    folder=Path(__file__).resolve().parent
    for p in sorted(folder.glob('*')):
        if p.suffix in ('.md','.py'):pins[str(p.relative_to(HERE))]=sha(p)
    output.mkdir(parents=True,exist_ok=False)
    write(output/'SEAL.json',{'created_at_utc':datetime.now(timezone.utc).isoformat(),
        'source_sha256':pins,'trained_heads_sha256':sha(trained/'heads.npz'),
        'original_head_seal_sha256':sha(trained/'HEAD_SEAL.json'),
        'normal_population':900137,'extra_write_population':900139,
        'fresh_population_not_generated':True,'primary_prior':'changed_metric',
        'secondary_prior':'original','head_or_state_updates':0})
    print(json.dumps({'sealed':True,'source_pins':len(pins),'head_sha256':sha(trained/'heads.npz')}),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    for n in ('output','trained'):parser.add_argument('--'+n,required=True,type=Path)
    args=parser.parse_args();run(args.output,args.trained)
