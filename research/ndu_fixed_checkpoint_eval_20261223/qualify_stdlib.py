"""Finite stdlib fixture checks; never run the model or open real media/weights."""
import argparse
import copy
from fractions import Fraction as F
import hashlib
import importlib
import json
import os
from pathlib import Path
import stat
import sys
import time
import traceback

SOURCE_RUNTIME_SHA='8560d4259860911970862e7c71d3d2feb3fcafa49b1e290ad9d9f45e81a55bf7'
ENV_SHA='363983cdb8f71767404cfc86a5d59cfaf5dbe9c68dd19ee2c5e0dd01df7b7821'


def need(ok,why):
    if not ok:raise ValueError(why)


def identity(raw):
    return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def encode(value):
    if isinstance(value,F):return {'fraction':[str(value.numerator),str(value.denominator)]}
    if isinstance(value,bytes):return {'bytes_hex':value.hex(),**identity(value)}
    if isinstance(value,dict):return {k:encode(v) for k,v in value.items()}
    if isinstance(value,(list,tuple)):return [encode(v) for v in value]
    return value


def canonical(value):
    return (json.dumps(encode(value),sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()


def put(path,value,raw=False):
    body=value if raw else canonical(value)
    need(len(body)<=4194304,'Bounded fixture/original file')
    path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    with path.open('xb') as f:
        os.chmod(f.fileno(),0o600);f.write(body);f.flush();os.fsync(f.fileno())
    need(path.read_bytes()==body,'Fixture output readback')
    return dict(name=path.name,**identity(body))


def source_snapshot(root,manifest,expected_sha,observed=None):
    raw=manifest.read_bytes()
    need(identity(raw)['sha256']==expected_sha,'Externally fixed complete candidate manifest')
    value=json.loads(raw)
    need(value.get('schema')=='fixed-pair-eval-candidate-source-manifest-v1'
         and type(value.get('files')) is dict,'Exact source-only manifest schema')
    actual={} if observed is None else observed
    for parent,children,names in os.walk(root,followlinks=False,onerror=lambda e:(_ for _ in ()).throw(e)):
        need(all(stat.S_ISDIR((Path(parent)/n).lstat().st_mode) for n in children),'Source directory type')
        for name in names:
            path=Path(parent)/name
            rel=path.relative_to(root).as_posix()
            need(path.resolve()==path and path.is_file() and path.stat().st_nlink==1,'Regular unique source')
            raw=path.read_bytes()
            need(len(raw)<=262144,'Single source cap')
            actual[rel]=identity(raw)
        need(len(actual)<=48,'Source count cap')
    need(set(actual)==set(value['files'])|{manifest.name},'Exact staged source namespace')
    need(all(actual[n]==v for n,v in value['files'].items()),'All staged source byte identities')
    need(sum(v['bytes'] for v in actual.values())<=524288,'Complete staged source cap')
    return actual


def fixture(summary,kind='constant'):
    qualities=([F(1,4),F(1,2),F(3,4),F(1)] if kind!='min' else [F(0),F(1),F(1),F(1)])
    payloads=[]
    for i in range(76):
        m=i%4
        values=qualities if i<4 or kind!='min' else [F(1),F(0),F(1),F(1)]
        raw=b'x' if m==0 else b'synthetic-opaque'
        q=values[m]
        if kind=='empty' and m==0:raw,q=b'',F(0)
        payloads.append(dict(mode=m,raw=raw,decoded=(True,(),None),quality=q))
    counts=([8]*64+[56]*8+[64]) if kind=='min' else [1]*72+[952]
    leaves=[]
    for i,count in enumerate(counts):
        ids=list(range(4)) if kind!='min' or i<64 else list(range(4,8))
        values=[payloads[j]['quality'] for j in ids]
        G=sum(values,F(0))/8+min(values)/2
        fee=F(5,32)
        leaves.append(dict(count=count,depth=0,payload_ids=ids,quality=G,fee=fee,
                           reward=G-fee,reward_q32_raw=round((G-fee)*(1<<32))))
    return dict(payloads=payloads,leaves=leaves)


def synthetic_config(contract,cp,environment):
    rows=[]
    for name in cp.INPUT_NAMES:
        pin=({'initial.f32le':cp.INITIAL,'initial.layout.json':cp.LAYOUTS['initial'],
              'head8.layout.json':cp.LAYOUTS['head8']}.get(name))
        if name=='natural-bank.zip':row=dict(contract.BANK_INPUT)
        elif pin:row=dict(name=name,**pin)
        else:row=dict(name=name,bytes=cp.LENGTH if name.endswith('.f32le') else 1024,sha256='1'*64)
        rows.append(row)
    value=dict(schema='fixed-pair-eval-private600-execution-v1',
        owning_task='synthetic-never-dispatched',mode='fixed-checkpoint-eval',arm='phase_trainable',
        cooperative_seconds=576,resource_profile=contract.PROFILE,
        resource_contract_sha256=contract.CONTRACT_SHA,input_manifest_sha256='2'*64,
        private_input_files=rows,core_manifest_sha256=contract.CORE_MANIFEST_SHA,
        environment=environment,source_manifest_sha256=SOURCE_RUNTIME_SHA,
        protocol_sha256=contract.PROTOCOL_SHA,independent_reader_manifest_sha256='3'*64)
    contract.validate_config(value)
    return value


def cases(root,runtime,environment,modules,bodies,records):
    summary,cp,contract,assembly,builder,gate=[modules[n] for n in
        ('heldout_summary','heldout_checkpoints','cloud_contract','source_assembly',
         'build_eval_candidate','artifact_gate')]
    def run(name,fn,reject=None):
        folder=root/'cases'/name
        folder.mkdir(mode=0o700,parents=True)
        observed=dict(id=name,expected_rejection=reject,passed=False)
        try:
            result=fn(folder)
            if reject is not None:raise AssertionError('Expected rejection was not raised')
            observed.update(passed=True,observation=result)
        except BaseException as exc:
            observed['exception']=dict(type=type(exc).__name__,message=str(exc),
                                        traceback=traceback.format_exc())
            observed['passed']=reject is not None and type(exc) is ValueError and reject in str(exc)
        records.append(observed)
        put(folder/'RESULT.json',observed)
    def law(folder,kind,expected):
        value=fixture(summary,kind);put(folder/'INPUT.json',value)
        result,atoms=summary.context_summary(value)
        put(folder/'OUTPUT.json',dict(summary=result,atoms=atoms))
        need(summary.q(result['exact_expectations']['G'])==expected,'Independent hand G')
        need(len(atoms)==73 and sum(x['count'] for x in atoms)==1024,'Complete synthetic atom mass')
        if kind=='constant':
            need(summary.q(result['exact_expectations']['reward'])==F(9,32),'Independent hand reward')
            need(result['exact_modal_quality']==[summary.pair(q) for q in (F(1,4),F(1,2),F(3,4),F(1))],
                 'Independent hand modal qualities')
        if kind=='min':
            need(expected==F(3,8) and F(5,8)-expected==F(1,4),'min-before-mean counterexample')
        if kind=='empty':
            need(summary.q(result['exact_expectations']['completion'])==0
                 and summary.q(result['exact_expectations']['failure'])==1
                 and summary.q(result['exact_expectations']['text_empty'])==1,
                 'Empty valid text must fail completion')
        return dict(G=expected)
    run('constant_exact_law',lambda p:law(p,'constant',F(7,16)))
    run('joint_min_before_expectation',lambda p:law(p,'min',F(3,8)))
    run('empty_text_completion',lambda p:law(p,'empty',F(9,32)))
    def ce(folder):
        def endpoint(x):return dict(numerator=str(x.numerator),denominator=str(x.denominator))
        first=dict(ce_interval=dict(lower=endpoint(F(1,4)),upper=endpoint(F(1,3))))
        second=dict(ce_interval=dict(lower=endpoint(F(-1,2)),upper=endpoint(F(-2,5))))
        put(folder/'INPUT.json',dict(initial=first,head8=second))
        result=summary.ce_difference(first,second);put(folder/'OUTPUT.json',result)
        lo,hi=F(-5,6),F(-13,20)
        need(result['quantized_interval']==[summary.pair(lo),summary.pair(hi)],'Negative exact CE interval')
        need(result['unquantized_interval']==[summary.pair(lo-F(1,1<<32)),summary.pair(hi+F(1,1<<32))],
             'Fixed quantization expansion')
        return result
    run('negative_paired_ce_interval',ce)
    def bundle(folder):
        private=b'{"synthetic":true}\n'
        rows={name:(name+' fixture').encode() for name in cp.INPUT_NAMES}
        raw=builder.native_bundle(private,rows)
        put(folder/'NATIVE_FORMAT_FIXTURE.zip',raw,raw=True)
        import io,zipfile
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            need(z.read('manifest.json')==private and all(z.read(n)==v for n,v in rows.items()),
                 'Every independent fixture ZIP member byte')
            header=len(raw)-len(private)-sum(map(len,rows.values()))
            need(header==sum(76+2*len(n.encode()) for n in ['manifest.json',*rows])+22,
                 'Exact seekable stored ZIP overhead')
        return dict(format_only=True,actual_native_plan_exercised=False,zip_identity=identity(raw))
    run('native_input_zip_format',bundle)
    run('complete_35_source_readback',lambda p:dict(files=len(bodies),
        sources={n:identity(v) for n,v in bodies.items()}) if len(bodies)==35 else
        (_ for _ in ()).throw(AssertionError('35 source files')))
    def changed_law(folder,field):
        tree=fixture(summary)
        if field=='mass':tree['leaves'][-1]['count']-=1
        elif field=='bool':tree['leaves'][0]['count']=True
        elif field=='q32':tree['leaves'][0]['reward_q32_raw']+=1
        elif field=='mode':tree['payloads'][0]['mode']=1
        put(folder/'INPUT.json',tree)
        summary.context_summary(tree)
    for name,field,message in (
            ('reject_wrong_mass','mass','Complete exact law mass'),
            ('reject_boolean_count','bool','Exact original count/depth'),
            ('reject_wrong_q32','q32','Original nearest-even Q32'),
            ('reject_wrong_modality_order','mode','Terminal modality order')):
        run(name,lambda p,field=field:changed_law(p,field),message)
    baseline=synthetic_config(contract,cp,environment)
    def changed_config(folder,kind):
        value=copy.deepcopy(baseline)
        if kind=='mode':value['mode']='capability-train'
        elif kind=='extra':value['training_requested']=True
        elif kind=='total':
            for row in value['private_input_files']:
                if row['name'] in ('initial.f32le','head8-head0-span.f32le'):row['bytes']=4194304
        elif kind=='order':value['private_input_files'].reverse()
        elif kind=='bool':value['private_input_files'][0]['bytes']=True
        put(folder/'INPUT.json',value)
        contract.validate_config(value)
    for name,kind,message in (
            ('reject_old_training_mode','mode','Exact explicitly versioned'),
            ('reject_extra_configuration','extra','Exact explicitly versioned'),
            ('reject_private_total_over_8MiB','total','Declared private input namespace/real byte total'),
            ('reject_unsorted_private_names','order','Declared private input namespace/real byte total'),
            ('reject_boolean_file_bytes','bool','Exact unique private file descriptors')):
        run(name,lambda p,kind=kind:changed_config(p,kind),message)
    def bad_checkpoint(folder):
        put(folder/'INPUT.json',dict(initial=b'synthetic-wrong',span=b'wrong',
                                     layouts=[b'{}',b'{}'],real_weights_read=False))
        cp.reconstruct(b'synthetic-wrong',b'wrong',b'{}',b'{}')
    run('reject_nonmatching_original_checkpoint',bad_checkpoint,'Exact initial/span byte extent')
    def imported(folder):
        need('torch' not in sys.modules,'No preexisting Torch import')
        put(folder/'INPUT.json',dict(synthetic_sys_modules_entry='torch',real_module_imported=False))
        sys.modules['torch']=object()
        try:cp.no_ml_imported()
        finally:del sys.modules['torch']
    run('reject_preexisting_ML_module',imported,
        'Complete checkpoint reconstruction must precede all ML/dependency imports')
    def bad_terminal(folder,state,code):
        terminal=dict(state=state,exit_code=code,cloud_execution_stopped=True,
            cloud_process_group_alive=False,artifact_manifest_sha256=hashlib.sha256(b'{}').hexdigest(),
            artifact_manifest_size=2)
        put(folder/'INPUT.json',dict(terminal=terminal,manifest={},config=baseline))
        gate.gate(folder,b'{}',terminal,baseline,'4'*64)
    run('reject_boolean_native_exit',lambda p:bad_terminal(p,'succeeded',False),
        'Bounded terminal identity and stopped group required')
    run('reject_failed_zero_native_exit',lambda p:bad_terminal(p,'failed',0),
        'Bounded terminal identity and stopped group required')
    def tamper(folder):
        copied=folder/'source'
        for name,raw in bodies.items():put(copied/name,raw,raw=True)
        target=copied/'heldout/heldout_worker.py'
        with target.open('ab') as f:
            f.write(b'# synthetic source alteration\n');f.flush();os.fsync(f.fileno())
        put(folder/'ALTERATION.json',dict(member='heldout/heldout_worker.py',after=identity(target.read_bytes()),
            original_runtime_root_untouched=True))
        assembly.load_runtime(copied)
    run('reject_mutated_source_original',tamper,'Assembled source byte identity differs')
    cp.no_ml_imported()
    return records,bodies


def main():
    ap=argparse.ArgumentParser()
    for name in ('candidate-manifest','candidate-manifest-sha256','runtime-root','environment','output'):
        ap.add_argument('--'+name,required=True)
    args=ap.parse_args()
    here=Path(__file__).resolve().parent
    manifest=Path(args.candidate_manifest)
    runtime,environment_path,output=Path(args.runtime_root),Path(args.environment),Path(args.output)
    need(manifest==here/'CANDIDATE_SOURCE_MANIFEST.json','Staged complete source manifest location')
    need(output.is_absolute() and output.parent.resolve()==output.parent
         and not output.exists() and not output.is_symlink(),'Fresh output')
    need(all(output!=p and p not in output.parents and output not in p.parents for p in (here,runtime)),
         'Output cannot pollute either source closure')
    need(output!=environment_path and output not in environment_path.parents,'Output cannot contain input metadata')
    before={}
    source_snapshot(here,manifest,args.candidate_manifest_sha256,before)
    protocol_raw=(here/'SYNTHETIC_PROTOCOL.json').read_bytes()
    protocol=json.loads(protocol_raw)
    env_raw=environment_path.read_bytes()
    need(identity(env_raw)['sha256']==ENV_SHA,'Exact source-derived prior environment metadata')
    environment=json.loads(env_raw)
    runtime_manifest=(runtime/'heldout/HELDOUT_SOURCE_MANIFEST.json').read_bytes()
    need(identity(runtime_manifest)['sha256']==SOURCE_RUNTIME_SHA,'Fixed runtime source-only closure')
    os.umask(0o077)
    output.mkdir(mode=0o700)
    report=dict(schema='fixed-pair-eval-stdlib-qualification-v1',completed=False,passed=False,
        candidate_source_manifest_sha256=args.candidate_manifest_sha256,
        runtime_source_manifest_sha256=SOURCE_RUNTIME_SHA,source_before=before,source_after={},
        source_only_environment_metadata=identity(env_raw),cases=[],failures=[],
        ML_imported=False,model_forward_calls=0,real_checkpoint_or_media_read=False,
        actual_eval_CLI_qualified=False,actual_native_profile_exercised=False,
        actual_successful_collection_gate_qualified=False,real_checkpoint_reconstruction_qualified=False)
    started=time.monotonic()
    bodies={}
    def failed(exc,stage):
        rendered=traceback.TracebackException.from_exception(exc,capture_locals=False,
            max_group_width=sys.maxsize,max_group_depth=sys.maxsize)
        full=''.join(rendered.format(chain=True))
        sys.stderr.write(full);sys.stderr.flush()
        report['failures'].append(dict(stage=stage,type=type(exc).__name__,message=str(exc),traceback=full))
    try:
        for name in before:put(output/'evidence/candidate_source'/name,(here/name).read_bytes(),raw=True)
        put(output/'evidence/environment.original.json',env_raw,raw=True)
        sys.dont_write_bytecode=True
        sys.path.insert(0,str(here))
        names=('heldout_summary','heldout_checkpoints','cloud_contract','source_assembly',
               'build_eval_candidate','artifact_gate')
        need(not any(n in sys.modules for n in names),'Fresh source helper namespace')
        modules={n:importlib.import_module(n) for n in names}
        modules['heldout_checkpoints'].no_ml_imported()
        bodies=modules['source_assembly'].load_runtime(runtime)
        for name,raw in bodies.items():put(output/'evidence/runtime_source'/name,raw,raw=True)
        cases(output,runtime,environment,modules,bodies,report['cases'])
        need([row['id'] for row in report['cases']]==protocol['ordered_case_ids'],'Complete fixed case order')
        need([row['id'] for row in report['cases'] if row['expected_rejection'] is not None]
             ==protocol['expected_rejection_ids'],'Complete fixed rejection set')
        report['completed']=True
    except BaseException as exc:
        failed(exc,'qualification')
    finally:
        try:
            source_snapshot(here,manifest,args.candidate_manifest_sha256,report['source_after'])
            need(report['source_after']==before,'Candidate source changed')
        except BaseException as exc:failed(exc,'candidate-source-postcheck')
        try:
            need(environment_path.read_bytes()==env_raw,'Environment metadata changed')
            if bodies:
                need(modules['source_assembly'].load_runtime(runtime)==bodies,'Runtime source changed')
            need((here/'SYNTHETIC_PROTOCOL.json').read_bytes()==protocol_raw,'Synthetic protocol changed')
        except BaseException as exc:failed(exc,'input-source-postcheck')
        report.update(wall_seconds=time.monotonic()-started,
            completed_case_count=len(report['cases']),
            expected_rejections=sum(r['expected_rejection'] is not None for r in report['cases']),
            passed=report['completed'] and not report['failures'] and all(r['passed'] for r in report['cases']))
        put(output/'QUALIFICATION.json',report)
        rows=[]
        for parent,_,names in os.walk(output):
            for name in names:
                path=Path(parent)/name
                rows.append(dict(name=path.relative_to(output).as_posix(),**identity(path.read_bytes())))
        rows.sort(key=lambda r:r['name'])
        need(len(rows)<=512 and sum(r['bytes'] for r in rows)<=32*1024**2,'Complete fixture output budget')
        put(output/'ARTIFACT_MANIFEST.json',dict(schema='fixed-pair-eval-stdlib-qualification-files-v1',
            files=rows,exact_namespace_excludes_only_this_manifest=True))
    print(json.dumps(dict(passed=report['passed'],case_count=len(report['cases']),
        expected_rejections=report['expected_rejections'],ML_imported=False,
        actual_eval_CLI_qualified=False),sort_keys=True))
    raise SystemExit(0 if report['passed'] else 1)


if __name__=='__main__':
    main()
