"""Replay two pinned, previously seen worlds before any fresh entropy.

No parameter, threshold or candidate selection is performed by this program.
All nine policies and both evaluation laws are completed on both worlds.
"""
from pathlib import Path
from collections import Counter
from fractions import Fraction as F
import argparse,gzip,hashlib,json,os,sys,time,traceback,importlib.util
sys.dont_write_bytecode=True

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--request',type=Path,required=True)
    ap.add_argument('--fixtures',type=Path,required=True)
    ap.add_argument('--output',type=Path,required=True)
    args=ap.parse_args();start,wall=time.process_time(),time.monotonic()
    import numpy as np
    local=Path(__file__).with_name('fresh_nine_readout_v1.py')
    spec=importlib.util.spec_from_file_location('nine_mechanics_runner',local)
    rmod=importlib.util.module_from_spec(spec);spec.loader.exec_module(rmod)
    r=json.loads(rmod.read(args.request));fixtures=json.loads(rmod.read(args.fixtures,r['mechanics_fixtures']['identity']))
    rmod.need(rmod.pin(local.read_bytes())==r['evaluator_identity'],'PINNED_RUNNER')
    rmod.need(set(fixtures)=={'iid','ood'},'TWO_FIXED_OLD_WORLDS')
    rmod.need(all(os.environ.get(k)=='1' for k in rmod.THREAD_KEYS),'SINGLE_THREAD_ENV')
    root=Path(r['source_root']);sources={n:rmod.read(root/n,r['source_pins'][n]) for n in rmod.SOURCE_FILES}
    raw={l:rmod.read(v['path'],v['identity']) for l,v in r['models'].items()}
    objects={l:json.loads(gzip.decompress(v)) for l,v in raw.items()}
    geometry=rmod.model_invariants(objects,r['model_contracts'])
    guard=rmod.module('evidence_io',sources['evidence_io.py'],root/'evidence_io.py')
    domain=rmod.module('domain',sources['domain.py'],root/'domain.py')
    domain.LABELS,domain.PAIRS,domain.WORLDS=rmod.LABELS,512,1024
    mods={}
    for name,path in (("common","reference/common.py"),("original_loader","reference/original_loader.py"),
        ("rn64_reference","reference/rn64_reference.py"),("selection_contract","selection_contract.py"),
        ("capture_head","reference/capture_head.py"),("actor_loader","actor_loader.py"),("actor_check","actor_check.py"),
        ("fp_environment","fp_environment.py"),("policy_flow","policy_flow.py")):
        mods[name]=rmod.module(name,sources[path],root/path)
    args.output.mkdir(parents=True,exist_ok=False,mode=0o700)
    out=guard.Artifacts(args.output,total=32<<20,per_file=16<<20);counts=Counter()
    result={'schema':'hepta.wsp.nine-readout-old-world-mechanics.v1','passed':False,
        'evaluator':r['evaluator_identity'],'models':{l:v['identity'] for l,v in r['models'].items()},
        'source':rmod.pin(Path(__file__).read_bytes()),'old_seen_fixture_pins':fixtures,
        'new_entropy_acquisitions':0,'new_generator_draws':0,'new_worlds':0,
        'parameter_selection_from_qualification':False,'population_quality_claim':False}
    actors=None;fingerprints=None
    try:
        assets=json.loads(sources['reference/original_ASSETS.json'])
        interfaces=mods['original_loader'].load_learned(np,root/'reference/assets/learned',assets['learned_sources'],assets['generator'])
        loader=mods['actor_loader'];Policy,legal,argmax,capsule=loader.load(np,{n:sources['reference/'+n] for n in loader.PINS},counts)
        actors={l:Policy(objects[l]) for l in rmod.CHECKPOINT_LABELS};check=mods['actor_check']
        fingerprints={l:check.actor_fingerprint(np,a) for l,a in actors.items()}
        fenv=mods['fp_environment'].ReadOnlyFenv(guard,json.loads(sources['FENV_CONTRACT.private.json']),counts)
        controls=fenv.observe()['controls']
        out.put_json('ACTOR_IDENTITIES_BEFORE.private.json',fingerprints)
        out.put_json('SOURCE_CAPSULE.private.json',capsule)
        seal=rmod.wire({'stage':'candidates_frozen','selection_law':'learned','models':result['models'],
            'purpose':'fixed already-seen mechanics qualification only; no final fresh-study freeze claimed'})
        independent=mods['original_loader'].load_independent_tables(np,interfaces,actors['e6'],Path(r['evaluation_root']),assets['evaluation_sources'],seal,rmod.pin(seal))
        callback=rmod.NineActualPolicy(np,actors,legal,argmax,check,mods['selection_contract'],fenv,controls,counts)
        rows=[]
        for split in ('iid','ood'):
            item=fixtures[split];oldraw=rmod.read(item['path'],item['identity'])
            decoded=gzip.decompress(oldraw).decode().splitlines();rmod.need(len(decoded)==1,'ONE_OLD_WORLD_RECORD')
            old=json.loads(decoded[0]);rmod.need(old['split']==split and old['index']==0,'FIXED_PREVIOUS_INDEX_ZERO')
            world=mods['policy_flow'].ReachableOriginalPolicy(old['public'],interfaces,actors['e6'],independent,callback,counts,rmod.budget)
            values={law:{label:world.evaluate(law,label) for label in rmod.LABELS} for law in rmod.LAWS}
            for law in rmod.LAWS:
                for label in rmod.LABELS:domain.parsed_distribution(domain.distribution_wire(values[law][label]),F(3))
                expected=domain.parsed_distribution(old['laws'][law]['e6'],F(3))
                rmod.need(values[law]['e6']==expected,'OLD_PARENT_EXACT_FULL_PMF_REPLAY')
            structural=rmod.structural_scope_record(values)
            record={'split':split,'index':0,'old_world':item['identity'],'public':old['public'],
                'laws':{law:{l:domain.distribution_wire(v) for l,v in arms.items()} for law,arms in values.items()},
                'structural_scope':structural}
            out.gzip_lines('worlds/'+split+'.jsonl.gz',[record])
            out.gzip_lines('actions/'+split+'.jsonl.gz',callback.take())
            out.gzip_lines('states/'+split+'.jsonl.gz',[{'state':v,'identity':rmod.pin(k)} for k,v in sorted(world.states.items())])
            rows.append({'split':split,'old_parent_PMF_exactly_replayed_both_laws':True,'structural_scope':structural})
        rmod.need(counts['complete_conditional_PMFs']==36,'TWO_TIMES_TWO_TIMES_NINE_PMFS')
        after={l:check.actor_fingerprint(np,a) for l,a in actors.items()}
        rmod.need(after==fingerprints,'ALL_ACTORS_UNCHANGED')
        rmod.need(fenv.observe()['controls']==controls,'FLOAT_CONTROLS_UNCHANGED')
        out.put_json('ACTOR_IDENTITIES_AFTER.private.json',after)
        result.update(passed=True,old_seen_world_executions=2,complete_conditional_PMFs=36,
            all_policies_executed=list(rmod.LABELS),parameter_geometry=geometry,world_checks=rows)
    except BaseException as exc:
        result['failure']={'type':type(exc).__name__,'message':str(exc),'traceback':traceback.format_exc(limit=18)}
    finally:
        for name,identity in r['source_pins'].items():rmod.read(root/name,identity)
        for label,item in r['models'].items():rmod.read(item['path'],item['identity'])
        result.update(counts=dict(counts),CPU_seconds=time.process_time()-start,wall_seconds=time.monotonic()-wall)
        out.put_json('RESULT.private.json',result);files=out.finish()
        rmod.put(args.output/'OUTPUT_MANIFEST.private.json',rmod.wire({'files':files,'result':rmod.pin((args.output/'RESULT.private.json').read_bytes())}))
    print(json.dumps({'passed':result['passed'],'counts':dict(counts),'CPU_seconds':result['CPU_seconds'],'failure':result.get('failure')}),flush=True)
    rmod.need(result['passed'],'OLD_WORLD_MECHANICS_INCOMPLETE')

if __name__=='__main__':main()
