"""Frozen full-credit or heads-slice qualification; retain every failed attempt."""
import argparse,base64,hashlib,json,platform,struct,sys,time,traceback
from pathlib import Path
import numpy as np
from full_contract import *
from full_qualification_cases import Qualification,sha
from full_native_runner import full_request,encode
from full_finite_differences import finite_differences
from reference import trunc


def read_parameters(path):
    data=json.loads(path.read_text())
    if data['source_commit']!=SOURCE_COMMIT:raise ValueError('source parameter identity')
    qb=base64.b64decode(data['q40_base64'],validate=True)
    fb=base64.b64decode(data['f32_base64'],validate=True)
    if len(qb)!=8*PARAMETERS or len(fb)!=4*PARAMETERS:raise ValueError('parameter byte extent')
    if sha(qb)!=data['q40_sha256'] or sha(fb)!=data['f32_sha256']:raise ValueError('parameter byte digest')
    params=list(struct.unpack('<'+'q'*PARAMETERS,qb))
    original=np.frombuffer(fb,dtype='<f4')
    if params!=[quantize(float(x)) for x in original]:raise ValueError('Q40 not the declared original F32 parameters')
    return params,data


def verify_frozen(root):
    freeze=json.loads((root/'preregistration_0001/FREEZE_RECEIPT.json').read_text())
    for name,expected in freeze['files'].items():
        raw=(root/name).read_bytes()
        if len(raw)!=expected['bytes'] or sha(raw)!=expected['sha256']:raise ValueError('changed frozen file '+name)
    note=json.loads((root/'preregistration_0001/CLARIFICATION_RECEIPT.json').read_text())
    raw=(root/'protocol/PREMEASUREMENT_CLARIFICATION.md').read_bytes()
    if len(raw)!=note['bytes'] or sha(raw)!=note['sha256']:raise ValueError('changed premeasurement clarification')


def check_build_source(build):
    root=Path(__file__).parent
    for field,path in [('full_sources',root),('forward_sources',root.parent),('partial_sources',root.parent/'eligibility_v1')]:
        for name,expected in build[field].items():
            if sha((path/name).read_bytes())!=expected:raise ValueError('changed compiled source '+field+'/'+name)


def main():
    p=argparse.ArgumentParser();p.add_argument('--artifact',type=Path,required=True)
    p.add_argument('--receipt',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--root',type=Path,required=True);p.add_argument('--parameters',type=Path,required=True)
    p.add_argument('--resource-evidence',type=Path,required=True);p.add_argument('--scope',choices=('heads','all'),required=True)
    args=p.parse_args();args.output.mkdir(parents=True,exist_ok=False)
    started=time.perf_counter_ns();cpu=time.process_time_ns();run=None;error=None;fd=None
    try:
        verify_frozen(args.root);build=json.loads(args.receipt.read_text());check_build_source(build)
        if build['scope']!=args.scope or not build['ok']:raise ValueError('build scope/status')
        params,parameter_identity=read_parameters(args.parameters)
        design_path=args.root/'preregistration_0001'/('FULL_DESIGN.json' if args.scope=='all' else 'HEAD_SLICE_DESIGN.json')
        design=json.loads(design_path.read_text())
        source=Path(__file__).parent
        snapshot={str(f.relative_to(source.parent)):f.read_text() for folder in (source,source.parent,source.parent/'eligibility_v1') for f in folder.glob('*.py')}
        (args.output/'SOURCE_SNAPSHOT.json').write_text(json.dumps(snapshot,indent=2,sort_keys=True)+'\n')
        manifest={'profile':FULL_PROFILE if args.scope=='all' else HEAD_SLICE_PROFILE,'scope':args.scope,
                  'premeasurement_commit':'22314480f689a5a986ea2bcd7c6f73f85e4c487c',
                  'source_commit':SOURCE_COMMIT,'compiler_commit':COMPILER_COMMIT,
                  'artifact_sha256':build['artifact_sha256'],'build_receipt_sha256':sha(args.receipt.read_bytes()),
                  'design_sha256':sha(design_path.read_bytes()),'parameters_sha256':sha(args.parameters.read_bytes()),
                  'q40_sha256':parameter_identity['q40_sha256'],'f32_sha256':parameter_identity['f32_sha256'],
                  'source_snapshot_sha256':sha((args.output/'SOURCE_SNAPSHOT.json').read_bytes()),
                  'resource':json.loads(args.resource_evidence.read_text()),'platform':platform.platform(),'python':sys.version,
                  'output_bytes':FULL_OUTPUT_WORDS*8,'owned_work_bytes':FULL_WORK_WORDS*8,
                  'input_bytes_at_max':full_input_words(MAX_EVENTS)*8,'native_allocation_count':1,
                  'native_artifact_bytes':args.artifact.stat().st_size,'input_preservation_scope':'legal disjoint live/exclusive borrowed ranges; every tested pair uses distinct allocations'}
        (args.output/'manifest.json').write_text(json.dumps(manifest,indent=2,sort_keys=True)+'\n')
        run=Qualification(args.output,args.artifact,build,params,args.scope)
        cases={case['name']:case for case in design['primary_cases']}
        for name,case in cases.items():run.valid(name,case,ordinary=name in design['ordinary_episodes'])
        checks_after_primary(run,cases,design,params)
        if all(name in run.observations for name in design['ordinary_episodes']+[design['low_rms_episode']]):
            fd=finite_differences(run.real_params,design,run.observations,args.output)
            run.record({'case':'frozen_finite_differences',**fd})
        else:run.record({'case':'frozen_finite_differences','ok':False,'failure':'required primary output unavailable; frozen grid retained without substitution'})
    except BaseException:
        error=traceback.format_exc()
        if run:run.record({'case':'harness','ok':False,'failure':error})
        (args.output/'harness_failure.txt').write_text(error)
    finally:
        records=run.records if run else []
        if run:run.native.close()
        summary={'ok':bool(records) and error is None and all(r['ok'] for r in records),
                 'scope':args.scope,'records':len(records),'failed':[r['case'] for r in records if not r['ok']],
                 'actual_native_calls':run.native.calls if run else 0,
                 'bitexact_scalar_checks':sum(r.get('bitexact_scalar_checks',0) for r in records),
                 'integer_forward_reverse_evaluations':run.integer_evaluations if run else 0,
                 'continuous_forward_reverse_evaluations':run.continuous_evaluations if run else 0,
                 'independent_eligibility_evaluations':run.subset_evaluations if run else 0,
                 'finite_difference_rows':fd['rows'] if fd else 0,
                 'finite_difference_objective_evaluations':fd['continuous_objective_evaluations'] if fd else 0,
                 'native_wall_ns':sum(r.get('native_wall_ns',0) for r in records),
                 'native_cpu_ns':sum(r.get('native_cpu_ns',0) for r in records),
                 'wall_ns':time.perf_counter_ns()-started,'cpu_ns':time.process_time_ns()-cpu}
        (args.output/'summary.json').write_text(json.dumps(summary,indent=2,sort_keys=True)+'\n');print(json.dumps(summary))
    return 0 if summary['ok'] else 1


def checks_after_primary(run,cases,design,params):
    case=dict(cases['first_reset_4']);case['state']=design['first_reset_replay_state']
    changed=run.valid('first_reset_alternate_initial',case)
    original=run.observations.get('first_reset_4')
    same=(changed is not None and original is not None and
          run.original_raw['first_reset_alternate_initial']==run.original_raw['first_reset_4'] and
          not any(changed['initial_adjoint']))
    run.record({'case':'first_reset_cuts_complete_initial_state','ok':bool(same)})

    reset=cases['every_reset_4'];components=[]
    for i in range(4):
        case={'rows':[reset['rows'][i]],'targets':[reset['targets'][i]],'state':reset['state']}
        components.append(run.valid('all_reset_component_'+str(i),case))
    whole=run.observations.get('every_reset_4')
    passed=False
    if whole is not None and all(x is not None for x in components):
        gradient=[trunc(sum(x['gradient'][j] for x in components),4) for j in range(PARAMETERS)]
        loss=trunc(sum(x['loss'] for x in components),4)
        features=[[trunc(v,4) for v in x['input_adjoint'][0]] for x in components]
        passed=(gradient==whole[0]['gradient'] and loss==whole[0]['loss'] and
                features==whole[0]['input_adjoint'] and not any(whole[0]['initial_adjoint']))
    run.record({'case':'all_reset_weighted_single_event_composition','ok':bool(passed),
                'divisor':4,'composition':'sum unnormalized one-event derivatives and losses, then truncate once'})

    case=cases['mixed_4'];raw=full_request(params,case['rows'],case['state'],case['targets'])
    words=list(struct.unpack('<'+'q'*(len(raw)//8),raw));invalid=[]
    for name,index,value in [('version',0,FULL_VERSION+1),('zero_events',1,0),('too_many_events',1,MAX_EVENTS+1),
                             ('target',full_targets_start(4),Q+1),('state',STATE_START,-1)]:
        changed=list(words);changed[index]=value;invalid.append((name,encode(changed),FULL_OUTPUT_WORDS*8))
    invalid.extend([('short_input',raw[:-1],FULL_OUTPUT_WORDS*8),
                    ('long_input',raw+b'\x00',FULL_OUTPUT_WORDS*8),
                    ('short_output',raw,FULL_OUTPUT_WORDS*8-1)])
    for name,request,extent in invalid:run.refused('invalid_'+name,request,1,extent)

    witness=[0]*PARAMETERS;witness[0]=6*Q
    for family in FAMILIES:
        start,rows,cols=layout()['head.'+family];start-=PARAM_START
        for row in range(rows):witness[start+row*cols]=7*Q
    features=[Q]+[0]*(INPUT-1);targets=[[-Q]*HEADS]
    raw=full_request(witness,[[0,features]],[Q//2]*STATE_WORDS,targets)
    run.refused('preregistered_hidden_adjoint_guard',raw,3)


if __name__=='__main__':raise SystemExit(main())

