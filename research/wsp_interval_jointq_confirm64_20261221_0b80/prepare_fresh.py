"""Copy immutable dependencies and freeze new64 before entropy acquisition."""
from pathlib import Path
import ast,datetime,json,shutil,sys,sysconfig
import numpy as np
from event_io import pin,read,json_read,jb,need

DEV=Path('/tmp/wsp0b80-six-arm-rog-v1')
OLD=Path('/tmp/wsp0b80-epoch241-rog-v1')
FIXED=('allowed_context.py','construct.py','evaluate.py','event_io.py','exact_graph.py','robust_interval.py','value_core.py')

def main(root):
    root=Path(root).resolve();need(not (root/'generation').exists(),'no generation before freeze')
    prior_raw=read(DEV/'PROTOCOL_FROZEN.json')
    need(pin(prior_raw)['sha256']=='c479f00a91ba0ed3a9ffc0c2abea75904145c354b5f725d5e6a7c307ca465fbb','unchanged six-arm v2 source protocol')
    p=json.loads(prior_raw)
    for name in FIXED:
        raw=read(DEV/name,p['files'][name])
        with (root/name).open('xb') as f:f.write(raw)
    for name in ('e6','r3'):
        target=root/('allowed/'+name+'.json.gz');target.parent.mkdir(parents=True,exist_ok=True)
        with target.open('xb') as f:f.write(read(DEV/('allowed/'+name+'.json.gz')))
    for source in sorted((DEV/'pinned').glob('*.py')):
        target=root/'pinned'/source.name;target.parent.mkdir(parents=True,exist_ok=True)
        with target.open('xb') as f:f.write(read(source))
    closure=root/'source_closure';closure.mkdir(exist_ok=False)
    identity_raw=read(OLD/'original_source/SOURCE_IDENTITY.json');identity=json.loads(identity_raw)
    with (closure/'SOURCE_IDENTITY.json').open('xb') as f:f.write(identity_raw)
    for name,pinned in identity['files'].items():
        raw=read(OLD/'original_source'/name,pinned);target=closure/name;target.parent.mkdir(parents=True,exist_ok=True)
        with target.open('xb') as f:f.write(raw)
    known=closure/'known_history';known.mkdir(exist_ok=False)
    histories=(('NEXT_KNOWN.private.jsonl','NEXT_KNOWN4304.private.jsonl','f68617422c3876661b3b43ccd339a5744c7a0d5355f304a68cd974a869760a4b'),
               ('NEXT_KNOWN.sha256.bin','NEXT_KNOWN4304.sha256.bin','7bd594b4f820946ffae395b1d83de342f6fcfc10bb5d94da3433c0da97232140'))
    for old,new,sha in histories:
        raw=read(OLD/'fresh64/actual'/old);need(pin(raw)['sha256']==sha,'frozen4304 history')
        with (known/new).open('xb') as f:f.write(raw)
    files={}
    for path in sorted(root.rglob('*')):
        if path.is_file():
            raw=path.read_bytes();files[str(path.relative_to(root))]=pin(raw)
            if path.suffix=='.py':ast.parse(raw,filename=str(path))
    frozen=dict(schema='hepta-six-arm-new64-confirmation-v1',frozen_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
        files=files,prior_candidate_protocol=pin(prior_raw),unchanged_candidate_sources=list(FIXED),
        dependency_read_directories=[str(Path(sysconfig.get_path('stdlib')).resolve()),str(Path(np.__file__).resolve().parent)],
        sample=dict(history_count=4304,worlds=64,iid=32,ood=32,entropy_calls=1,entropy_bytes=131072,
                    slots_per_domain=4096,peer_duplicates='retained; no redraw',all_graphs_before_Actor=True),
        caps=dict(cpu_seconds=900,wall_seconds=1200,memory_bytes=2147483648,total_phase_output_bytes=536870912,
                  states_per_world=5461,total_states=349504,Actor_calls=699008),
        evaluations=dict(arms=['e6','r3','point_A','robust_A','terminal_B','joint_C'],C_maxDP=64,
                         legacy_policy_DP=768,posterior_canonical_DP=768,complete_binary_PMF=768),
        proposal_wrapper_changes='Only frozen history identity/count/path; inspect HISTORY_WRAPPER_ONLY.diff',
        no_threshold_or_rule_change_from_development=True,production_NDU_qualified=False)
    with (root/'FRESH_PROTOCOL_FROZEN.json').open('xb') as f:f.write(jb(frozen))
    print(json.dumps(dict(protocol=pin(jb(frozen)),files=len(files),entropy_calls=0,Actor_calls=0,DP_calls=0)),flush=True)

if __name__=='__main__':main(sys.argv[1])
