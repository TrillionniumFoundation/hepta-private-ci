"""Execute exactly the published full-update roster and retain all outcomes."""
import argparse,json,platform,struct,sys,time,traceback
from pathlib import Path
from full_update_contract import *
from full_update_cases import Qualification,sha,write_json,durable_write
from full_native_runner import full_request,encode
from qualify_full import read_parameters,verify_frozen

PREMEASUREMENT_COMMIT='62ea4ee74f032fb8e3bca0b8a0fd96cf4fd4492c'
DESIGN_SHA='4ab0671d1394971c4d86b44c3b712c1a94ecc6379a5ec221d02fe7113fa2e1ab'

def check_frozen(root):
    verify_frozen(root)
    receipt=root/'full_update_preregistration_0001/FREEZE_RECEIPT.json'
    if sha(receipt.read_bytes())!='9b67c04b50a3eb806ab807f0d1f1cc7a2e8f3f47ed0d6e674d6e260811d70071':
        raise ValueError('full-update freeze identity')
    freeze=json.loads(receipt.read_text())
    for original,spec in freeze['files'].items():
        parts=original.split('/full_credit_native_recovery/')
        if len(parts)!=2:raise ValueError('unknown frozen-path mapping')
        relative=Path(parts[1])
        if relative.is_absolute() or '..' in relative.parts:raise ValueError('unsafe frozen path')
        data=(root/relative).read_bytes()
        if len(data)!=spec['bytes'] or sha(data)!=spec['sha256']:
            raise ValueError('changed premeasurement file '+str(relative))
    path=root/'full_update_preregistration_0001/UPDATE_DESIGN.json'
    if sha(path.read_bytes())!=DESIGN_SHA:raise ValueError('update design identity')
    return json.loads(path.read_text())

def check_build(build):
    source=Path(__file__).parent
    for field,d in [('update_sources',source),('full_sources',source.parent/'full_credit_v1'),
                    ('forward_sources',source.parent),('partial_sources',source.parent/'eligibility_v1')]:
        for name,digest in build[field].items():
            if sha((d/name).read_bytes())!=digest:raise ValueError('compiled source changed '+field+'/'+name)
    if (not build['ok'] or build['experiment_profile']!=FULL_UPDATE_PROFILE or
        build['premeasurement_design_sha256']!=DESIGN_SHA or build['compiler_commit']!=COMPILER_COMMIT):
        raise ValueError('build contract identity')

def check_parity(parity,design,cases,params):
    manifest=json.loads((parity/'manifest.json').read_text());summary=json.loads((parity/'summary.json').read_text())
    if (not summary['ok'] or manifest['scope']!='all' or
        manifest['artifact_sha256']!=design['source_full_artifact_sha256'] or
        manifest['q40_sha256']!=design['q40_parameters_sha256']):raise ValueError('full-credit parity provenance')
    records={}
    for name in design['retained_full_credit_parity_cases']:
        case=cases[name];request=(parity/(name+'.request.bin')).read_bytes()
        if request!=full_request(params,case['rows'],case['state'],case['targets']):
            raise ValueError('full-credit parity input identity '+name)
        out=(parity/(name+'.output.bin')).read_bytes()
        if len(out)!=FULL_OUTPUT_WORDS*8:raise ValueError('full-credit parity output extent')
        records[name]={'request_sha256':sha(request),'output_sha256':sha(out)}
    return records

def frozen_malformed(run,case,design,params):
    raw=run.native.request(params,case,0);words=list(struct.unpack('<'+'q'*(len(raw)//8),raw))
    changes={'version':(0,FULL_UPDATE_VERSION+1),'zero_events':(1,0),
        'too_many_events':(1,MAX_EVENTS+1),'target':(full_targets_start(len(case['rows'])),Q+1),
        'state':(STATE_START,-1),'negative_rate':(len(words)-1,-1),'too_large_rate':(len(words)-1,Q+1),
        'frozen_input_bias':(PARAM_START+parameter_blocks()['input.bias']['start'],1),
        'too_large_parameter':(PARAM_START,8*Q+1),'minimum_i64_parameter':(PARAM_START,-(1<<63)),
        'minimum_i64_rate':(len(words)-1,-(1<<63))}
    for name in design['malformed_controls']:
        extent=FULL_UPDATE_OUTPUT_WORDS*8
        if name=='short_input':request=raw[:-1]
        elif name=='long_input':request=raw+b'\x00'
        elif name=='short_output':request=raw;extent-=1
        else:
            index,value=changes[name];copy=list(words);copy[index]=value;request=encode(copy)
        run.refused('invalid_'+name,request,extent)
    for offset in design['abi_overlap_output_offsets_bytes']:
        run.overlap('abi_overlap_'+str(offset),raw,offset)

def main():
    p=argparse.ArgumentParser()
    for name in ('artifact','receipt','output','root','parameters','resource-evidence','parity-root'):
        p.add_argument('--'+name,type=Path,required=True)
    args=p.parse_args();args.output.mkdir(parents=True,exist_ok=False)
    wall=time.perf_counter_ns();cpu=time.process_time_ns();run=None;error=None;selected={}
    try:
        design=check_frozen(args.root);build=json.loads(args.receipt.read_text());check_build(build)
        params,identity=read_parameters(args.parameters)
        if identity['q40_sha256']!=design['q40_parameters_sha256'] or identity['f32_sha256']!=design['f32_parameters_sha256']:
            raise ValueError('original parameter identity')
        cases={c['name']:c for c in design['valid_inputs']}
        parity=check_parity(args.parity_root,design,cases,params)
        source=Path(__file__).parent
        sources={str(f.relative_to(source.parent)):f.read_text()
          for folder in (source,source.parent,source.parent/'full_credit_v1',source.parent/'eligibility_v1')
          for f in sorted(folder.glob('*.py'))}
        write_json(args.output/'SOURCE_SNAPSHOT.json',sources)
        manifest={'schema':'hepta.full-update-qualification-manifest.v1','profile':FULL_UPDATE_PROFILE,
            'premeasurement_commit':PREMEASUREMENT_COMMIT,'source_commit':SOURCE_COMMIT,'compiler_commit':COMPILER_COMMIT,
            'artifact_sha256':build['artifact_sha256'],'artifact_bytes':args.artifact.stat().st_size,
            'build_receipt_sha256':sha(args.receipt.read_bytes()),'design_sha256':DESIGN_SHA,
            'parameters_sha256':sha(args.parameters.read_bytes()),'q40_sha256':identity['q40_sha256'],
            'f32_sha256':identity['f32_sha256'],'source_snapshot_sha256':sha((args.output/'SOURCE_SNAPSHOT.json').read_bytes()),
            'full_credit_parity_sources':parity,'resource':json.loads(args.resource_evidence.read_text()),
            'platform':platform.platform(),'python':sys.version,'ambient_parameter_coordinates':PARAMETERS,
            'writable_parameter_coordinates':WRITABLE_PARAMETERS,'frozen_parameter_coordinates':FROZEN_PARAMETERS,
            'peak_owned_bytes':FULL_UPDATE_PEAK_OWNED_BYTES,'output_bytes':FULL_UPDATE_OUTPUT_WORDS*8,
            'maximum_input_bytes':full_update_input_words(MAX_EVENTS)*8,
            'publication_semantics':'output unchanged on normal refusal; caller persists version only after successful status, not hardware transaction atomicity',
            'evidence_persistence':'file flush/fsync and parent-directory fsync; request and intent before call, raw return bytes before completed dispatch; failures stop further calls',
            'scientific_protocol_unchanged':True,'new_finite_difference_rows':0,
            'independent_interval_status':'pending; native gate never substitutes for continuous endpoint proof'}
        write_json(args.output/'manifest.json',manifest)
        run=Qualification(args.output,args.artifact,build,params,args.parity_root)
        labels={}
        for name in design['ordinary_episodes']:
            labels[name]={}
            for index,rate_string in enumerate(design['candidate_rates_q40_decimal']):
                rate=int(rate_string);label=name+'_rate_'+format(index,'02');labels[name][rate]=label
                run.valid(label,cases[name],rate,parity_name=name,role='grid')
        for name in design['zero_only_case_names']:
            run.valid(name+'_rate_zero',cases[name],0,parity_name=name if name in parity else None,role='zero_control')
        for name in design['ordinary_episodes']:
            choice=next((int(r) for r in design['selection_rate_order_q40_decimal']
                if labels[name][int(r)] in run.native_accepted),None)
            if choice is None:
                selected[name]=None
                run.record({'case':name+'_followup_unavailable','role':'selection','ok':False,
                    'failure':'no native-accepted positive rate in the unchanged frozen grid'})
                continue
            label=labels[name][choice];params_after=run.native_accepted[label]['parameters']
            selected[name]={'native_source_case':label,'rate_q40_decimal':str(choice),
                'selection_depends_only_on_native_status':True,'parameters_sha256':sha(encode(params_after))}
            run.record({'case':name+'_selection','role':'selection','ok':True,**selected[name]})
            run.valid(name+'_selected_followup',cases[name],choice,parameters=params_after,role='followup')
        for witness in design['refusal_witnesses']:
            parameters=[0]*PARAMETERS
            for item in witness['sparse_parameters']:parameters[item['index']]=int(item['value_q40_decimal'])
            run.valid(witness['name'],witness,int(witness['rate_q40_decimal']),parameters=parameters,
                expected_status=witness['expected_status'],role='refusal_witness')
        frozen_malformed(run,cases[design['malformed_base_case']],design,params)
        actual_followups=sum(value is not None for value in selected.values())
        run.record({'case':'fixed_roster_complete','role':'roster','ok':run.native.calls==48+actual_followups,
            'actual_native_calls':run.native.calls,'expected_native_calls':48+actual_followups,
            'selected_followups':actual_followups,'frozen_full_credit_fd_rows_reused':912,'new_finite_difference_rows':0})
    except BaseException:
        error=traceback.format_exc();durable_write(args.output/'harness_failure.txt',error.encode())
        if run:run.record({'case':'harness','role':'harness','ok':False,'failure':error})
    finally:
        records=run.records if run else []
        if run:run.native.close()
        write_json(args.output/'ENDPOINT_REQUEST_MANIFEST.json',{
            'schema':'hepta.full-update-endpoint-inventory.v1',
            'source':'all status-zero native outputs retained before any reference assertion',
            'positive':run.endpoints if run else [],'zero':run.zero_endpoints if run else [],
            'independent_interval_status':'pending','selected_followups':selected})
        native_ok=bool(records) and error is None and all(r['ok'] for r in records)
        summary={'schema':'hepta.full-update-qualification-summary.v1','native_qualification_ok':native_ok,
            'overall_full_update_qualified':False,'independent_interval_status':'pending',
            'profile':FULL_UPDATE_PROFILE,'records':len(records),'failed':[r['case'] for r in records if not r['ok']],
            'actual_native_calls':run.native.calls if run else 0,
            'native_status_histogram':{str(k):sum(r['status']==k for r in run.native_observations.values())
                for k in sorted({r['status'] for r in run.native_observations.values()})} if run else {},
            'native_accepted_calls':len(run.native_accepted) if run else 0,
            'positive_endpoint_pairs':len(run.endpoints) if run else 0,'zero_endpoint_pairs':len(run.zero_endpoints) if run else 0,
            'bitexact_scalar_checks':sum(r.get('bitexact_scalar_checks',0) for r in records),
            'full_credit_parity_scalar_checks':sum(r.get('full_credit_parity_scalar_checks',0) for r in records),
            'frozen_coordinate_checks':sum(r.get('frozen_coordinate_checks',0) for r in records),
            'integer_update_evaluations':run.integer_updates if run else 0,
            'integer_full_evaluation_attempts':run.integer_full_attempts if run else 0,
            'continuous_reverse_evaluation_attempts':run.continuous_reverse_calls if run else 0,
            'continuous_objective_evaluation_attempts':run.continuous_objective_calls if run else 0,
            'new_finite_difference_rows':0,'selected_followups':selected,
            'native_wall_ns':sum(r.get('native_wall_ns',0) for r in run.native_observations.values()) if run else 0,
            'native_cpu_ns':sum(r.get('native_cpu_ns',0) for r in run.native_observations.values()) if run else 0,
            'wall_ns':time.perf_counter_ns()-wall,'cpu_ns':time.process_time_ns()-cpu}
        write_json(args.output/'summary.json',summary);print(json.dumps(summary))
    return 0 if summary['native_qualification_ok'] else 1

if __name__=='__main__':raise SystemExit(main())
