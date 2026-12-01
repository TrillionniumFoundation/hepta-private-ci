"""Transparent ENOSPC recovery of the original draw; never draws new entropy.

Only the execution controller is adapted. The native binary, checkpoints,
world seeds, numerical checks, quality thresholds and statistical gates remain
the pre-entropy versions. Completed batches are not reevaluated. Complete
generated source inputs from the failed batch are reused byte-for-byte.
"""
import difflib
import hashlib
import json
from pathlib import Path
import shutil
import sys
import time


def main(arguments):
    original,candidates,programs,prior_confirmation,output=map(Path,arguments[:5])
    protocol_commit=arguments[5]
    directory=Path(__file__).parent
    frozen_source=(directory/'confirm.py').read_text()
    manifest=json.loads((directory/'SOURCE_MANIFEST.json').read_text())
    assert hashlib.sha256(frozen_source.encode()).hexdigest()==manifest['confirm.py']['sha256']
    seal_raw=(output/'INPUT_SEAL.json').read_bytes();seal=json.loads(seal_raw)
    seeds=(output/'SEEDS.private.bin').read_bytes()
    assert len(seeds)==512*32 and hashlib.sha256(seeds).hexdigest()==seal['seeds_sha256']
    assert seal['protocol_commit']==protocol_commit=='39667b181a3fcfd1a37014b9a3f0f41e3cf4fd88'
    observations=[json.loads(line) for line in (output/'OBSERVATIONS.jsonl').read_text().splitlines()]
    assert len(observations)==256 and [r['ordinal'] for r in observations]==list(range(256))
    runs=json.loads((output/'NATIVE_RUNS.json').read_text())
    assert len(runs)==5 and all(x['returncode']==0 for x in runs[:4]) and runs[4]['returncode']==101
    failed=output/'interruption_attempt1';failed.mkdir(exist_ok=False)
    shutil.copyfile(output/'NATIVE_RUNS.json',failed/'NATIVE_RUNS.json')
    shutil.copyfile(output/'native_04.output.private.bin',failed/'native_04.output.partial.bin')
    shutil.copyfile(output/'RESULT.json',failed/'RESULT.empty.json')
    changes=[]

    def replace(old,new):
        nonlocal frozen_source
        assert frozen_source.count(old)==1
        frozen_source=frozen_source.replace(old,new)
        changes.append({'old':old,'new':new})

    replace('    output.mkdir(exist_ok=False)','    assert output.is_dir()')
    replace("    seeds=os.urandom(512*32);(output/'SEEDS.private.bin').write_bytes(seeds)",
            "    seeds=(output/'SEEDS.private.bin').read_bytes(); assert len(seeds)==512*32\n    assert digest(seeds)==RECOVERY_SEEDS_SHA")
    old="""    (output/'INPUT_SEAL.json').write_bytes(canonical({'protocol_commit':protocol_commit,'protocol_sha256':digest(protocol_raw),
        'candidate_pins_sha256':digest(pins_raw),'candidate_pins':pins,'source_pins':source_pins,
        'seeds_sha256':digest(seeds),'entropy_calls':1,'worlds':512,'numpy':np.__version__})+b'\\n')"""
    new="""    restored_seal=canonical({'protocol_commit':protocol_commit,'protocol_sha256':digest(protocol_raw),
        'candidate_pins_sha256':digest(pins_raw),'candidate_pins':pins,'source_pins':source_pins,
        'seeds_sha256':digest(seeds),'entropy_calls':1,'worlds':512,'numpy':np.__version__})+b'\\n'
    assert restored_seal==(output/'INPUT_SEAL.json').read_bytes()"""
    replace(old,new)
    replace("    observations=[];native_runs=[];seen=set();all_states=0;path_totals={'visited_states':0,'terminal_state_tick_events':0,'positive_edges':0}",
            "    observations=list(RECOVERY_OBSERVATIONS);native_runs=list(RECOVERY_SUCCESSFUL_RUNS)\n    seen={r['schedule_sha256'] for r in observations};all_states=sum(r['states'] for r in observations)\n    path_totals={k:sum(r['path_check'][k] for r in observations) for k in ('visited_states','terminal_state_tick_events','positive_edges')}")
    replace('        for batch in range(8):','        for batch in range(4,8):')
    old="""                graph=vg.build(ctx,public,model,20000,budget)
                x,cache=vg.semantic_inputs(ctx,public,policy,graph['states'],budget)
                hidden=vg.strict_hidden(model,x)
                original_graph=dc.serializable(graph)
                raw_graph=canonical(original_graph)
                scores={a:vg.strict_scores(heads[a],hidden)[0] for a in head_arms}
                folder=output/f'world_{ordinal:03}';folder.mkdir()
                (folder/'graph.private.json.gz').write_bytes(gzip.compress(raw_graph,mtime=0))
                np.savez_compressed(folder/'inputs.private.npz',hidden=hidden,inputs=x,**{a+'_scores':s for a,s in scores.items()})"""
    new="""                folder=output/f'world_{ordinal:03}'
                if ordinal<320:
                    assert folder.is_dir()
                    raw_graph=gzip.decompress((folder/'graph.private.json.gz').read_bytes())
                    original_graph=json.loads(raw_graph);graph=original_graph
                    assert graph['public']==dc.serializable(public)
                    with np.load(folder/'inputs.private.npz',allow_pickle=False) as saved:
                        x=saved['inputs'].copy();hidden=saved['hidden'].copy()
                        scores={a:saved[a+'_scores'].copy() for a in head_arms}
                    assert hidden.shape==(len(graph['states']),49) and x.shape==(len(graph['states']),85)
                    assert all(np.isfinite(value).all() for value in [x,hidden,*scores.values()])
                    physical_keys={(s['tick'],tuple((r['observation_tick'],r['observation'],r['reliability']) for r in s['history'])) for s in graph['states']}
                    cache={'physical_feature_keys':len(physical_keys),'complete_feature_rows':len(hidden)}
                    RECOVERY_REUSED_SOURCE.append(ordinal)
                else:
                    graph=vg.build(ctx,public,model,20000,budget)
                    x,cache=vg.semantic_inputs(ctx,public,policy,graph['states'],budget)
                    hidden=vg.strict_hidden(model,x)
                    original_graph=dc.serializable(graph)
                    raw_graph=canonical(original_graph)
                    scores={a:vg.strict_scores(heads[a],hidden)[0] for a in head_arms}
                    folder.mkdir()
                    (folder/'graph.private.json.gz').write_bytes(gzip.compress(raw_graph,mtime=0))
                    np.savez_compressed(folder/'inputs.private.npz',hidden=hidden,inputs=x,**{a+'_scores':s for a,s in scores.items()})"""
    replace(old,new)
    replace("            input_path.write_bytes(native_in)","            if batch==4: assert input_path.read_bytes()==native_in\n            else: input_path.write_bytes(native_in)")
    assert 'os.urandom(' not in frozen_source
    baseline=(directory/'confirm.py').read_text()
    diff=''.join(difflib.unified_diff(baseline.splitlines(True),frozen_source.splitlines(True),fromfile='frozen-confirm.py',tofile='same-draw-recovery-controller.py'))
    (failed/'CONTROLLER_PATCH.diff').write_text(diff)
    start={'status':'RECOVERY_STARTED','reason':'native output write failed with ENOSPC; failure-result write also exhausted /tmp',
        'completed_worlds_retained':256,'generated_unscored_worlds_reused':64,'remaining_new_source_worlds':192,
        'frozen_protocol_commit':protocol_commit,'candidate_pins_unchanged':True,'seeds_sha256':seal['seeds_sha256'],
        'second_entropy_draw':False,'new_native_program':False,'frozen_controller_sha256':hashlib.sha256(baseline.encode()).hexdigest(),
        'recovery_controller_sha256':hashlib.sha256(frozen_source.encode()).hexdigest(),'patch_sha256':hashlib.sha256(diff.encode()).hexdigest(),
        'first_completed_prefix_self_cpu_seconds':54.336253388,'first_completed_prefix_wall_seconds':56.123109690001,
        'first_attempt_cpu_tail_after_prefix_unmeasured':True,'first_failed_native_child_cpu_seconds':runs[4]['child_cpu_seconds'],
        'complete_first_attempt_native_runs_preserved':True,'input_seal_unchanged_sha256':hashlib.sha256(seal_raw).hexdigest()}
    (output/'RECOVERY_START.json').write_text(json.dumps(start,indent=2)+'\n')
    namespace={'__name__':'hepta_frozen_confirmation_recovery','__file__':str(directory/'confirm.py'),
        'RECOVERY_SEEDS_SHA':seal['seeds_sha256'],'RECOVERY_OBSERVATIONS':observations,
        'RECOVERY_SUCCESSFUL_RUNS':runs[:4],'RECOVERY_REUSED_SOURCE':[]}
    exec(compile(frozen_source,str(directory/'confirm.py')+'[same-draw recovery]','exec'),namespace)
    success=namespace['run'](original,candidates,programs,prior_confirmation,output,protocol_commit)
    assert (output/'INPUT_SEAL.json').read_bytes()==seal_raw and (output/'SEEDS.private.bin').read_bytes()==seeds
    result=json.loads((output/'RESULT.json').read_text())
    result['resource_interruption_recovery']=dict(start,reused_source_ordinals=namespace['RECOVERY_REUSED_SOURCE'],
        recovery_self_cpu_seconds=result['self_cpu_seconds'],recovery_wall_seconds=result['wall_seconds'])
    result['resume_process_source_work']=result.pop('new_hidden_source_work',None)
    if success:
        all_rows=[json.loads(line) for line in (output/'OBSERVATIONS.jsonl').read_text().splitlines()]
        result['aggregate_source_work_from_complete_artifacts']={'own_graphs':512,'hidden_forward_calls':512,
            'hidden_forward_rows':sum(r['states'] for r in all_rows),'readout_forward_calls':512*6,
            'readout_forward_rows':sum(r['states'] for r in all_rows)*6,
            'physical_feature_calls':sum(r['cache']['physical_feature_keys'] for r in all_rows),
            'completed_source_worlds_repeated':0,'native_input_batch_repeated_after_output_write_failure':4}
    (output/'RESULT.json').write_text(json.dumps(result,sort_keys=True,separators=(',',':'))+'\n')
    print(json.dumps({'recovery_success':success,'reused_source_worlds':len(namespace['RECOVERY_REUSED_SOURCE']),'second_entropy_draw':False}),flush=True)
    return success


if __name__=='__main__':
    raise SystemExit(0 if main(sys.argv[1:]) else 1)
