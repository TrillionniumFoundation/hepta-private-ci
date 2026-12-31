"""Eight new synthetic adapter boundaries; zero actual input or solver use."""
from pathlib import Path
from fractions import Fraction as F
import copy
import hashlib
import json
import os
import resource
import subprocess
import sys
import time
import traceback
import interval_actual_binding as bind
import interval_actual_runner as runner
import synthetic_metadata as fixture

ROOT=Path(__file__).resolve().parent
OUT=ROOT/'boundary_qualification_v1'
COUNTS=dict(cases_attempted=0,cases_passed=0,expected_rejections=0,operator_CLI_attempted=0,operator_CLI_completed=0,operator_CLI_timed_out=0,source_reads_attempted=0,source_reads_completed=0,source_read_bytes=0)
WORK=[]
CLI_EVENTS=[]
CLI_TIMEOUT_SECONDS=30
CLI_REAP_SECONDS=5
ROLES={'arithmetic':'interval_arithmetic.py','point':'interval_point_oracle.py','solver':'interval_solver.py',
       'parent_binding':'parent_point_binding.py','adapter_binding':'interval_actual_binding.py',
       'runner':'interval_actual_runner.py','operator':'interval_actual_operator.py','operator_helpers':'frozen_cleanup_helper.py'}
NAMES=list(ROLES.values())+['synthetic_metadata.py','test_interval_actual_binding.py','cli_stub.py',
                          'boundary_qualification_operator.py','OPERATOR_DERIVATION_V1.json']


def source_bytes(name):
    COUNTS['source_reads_attempted']+=1
    raw=(ROOT/name).read_bytes()
    COUNTS['source_reads_completed']+=1;COUNTS['source_read_bytes']+=len(raw)
    return raw


def records():
    out={}
    for n in NAMES:
        raw=source_bytes(n);out[n]=dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
    return out


def prepared():
    snapshot=records()
    refs={r:dict(path=str(ROOT/n),**snapshot[n]) for r,n in ROLES.items()}
    bound,docs,ids,sources=fixture.fixtures(refs)
    proofs=fixture.qualification_docs(sources)
    return bound,docs,ids,sources,proofs


def work(label):
    w={};WORK.append(dict(label=label,work=w));return w


def reject(fn):
    try:fn()
    except (ValueError,TypeError,KeyError) as error:
        COUNTS['expected_rejections']+=1
        return type(error).__name__
    raise AssertionError('expected boundary rejection missing')


def complete_context():
    b,d,ids,src,proof=prepared();w=work('complete')
    bind.core_qualification(proof,src,w);bind.adapter_qualification(proof,src,w)
    ref=bind.exact_reference(b,d,ids,w)
    payload,context=bind.make_context(b,ids,src,copy.deepcopy(bind.NUMERIC),ref,w)
    assert context==bind.digest(payload) and payload['ownership']==bind.ownership()
    assert len(payload['all_input_identities'])==20 and len(payload['physical_rows'])==764
    reviewed=('arithmetic','point','solver','parent_binding','adapter_binding','runner','operator','operator_helpers')
    review=dict(schema='hepta.interval-point.actual-root-review.v1',accepted_for_one_actual=True,
                request_id='synthetic-new',source_sha256={k:src[k]['sha256'] for k in reviewed},
                input_identities={k:bind.identity(v,w) for k,v in sorted(ids.items())},numeric_profile=copy.deepcopy(bind.NUMERIC))
    bind.root_review(review,src,ids,bind.NUMERIC,'synthetic-new',w)
    return dict(context=context,metadata_only=True,ownership_columns=764)


def context_faults():
    b,d,ids,src,proof=prepared();ref=bind.exact_reference(b,d,ids,work('context_ref'))
    original=bind.make_context(b,ids,src,copy.deepcopy(bind.NUMERIC),ref,work('context_base'))[1]
    bad=copy.deepcopy(b);bad['ownership']['worker_0'][0]=1
    a=reject(lambda:bind.make_context(bad,ids,src,bind.NUMERIC,ref,work('bad_ownership')))
    profile=copy.deepcopy(bind.NUMERIC);profile['target_gap']['denominator_hex']='0x1'
    c=reject(lambda:bind.make_context(b,ids,src,profile,ref,work('bad_target')))
    badsrc=copy.deepcopy(src);badsrc['arithmetic']['sha256']='0'*64
    e=reject(lambda:bind.make_context(b,ids,badsrc,bind.NUMERIC,ref,work('bad_core_sha')))
    other=copy.deepcopy(ids);other['global_freeze']['sha256']='1'*64
    altered=bind.make_context(b,other,src,bind.NUMERIC,ref,work('input_digest_changes'))[1]
    assert altered!=original
    other_src=copy.deepcopy(src);other_src['adapter_receipt']['sha256']='2'*64
    assert bind.make_context(b,ids,other_src,bind.NUMERIC,ref,work('source_digest_changes'))[1]!=original
    return dict(rejections=[a,c,e],all_input_and_source_identity_changes_context=True)


def old_reference_faults():
    b,d,ids,src,proof=prepared()
    changes=[
        lambda x:x['exact_cost'].__setitem__('terminal_unknown',True),
        lambda x:x['exact_cost']['artifacts']['POINT_RESULTS.public.json'].__setitem__('sha256','0'*64),
        lambda x:x['exact_public']['file_read_ledger'][-1].__setitem__('sha256','0'*64),
        lambda x:x['exact_public']['inherited_binding'].__setitem__('parent_id','0'*64)]
    errors=[]
    for i,change in enumerate(changes):
        bad=copy.deepcopy(d);change(bad)
        errors.append(reject(lambda bad=bad,i=i:bind.exact_reference(b,bad,ids,work('old_reference_bad_'+str(i)))))
    return dict(rejections=errors)


def qualification_faults():
    b,d,ids,src,proof=prepared()
    mutations=[
        lambda x:x['core_controls_v1'].__setitem__('passed',16),
        lambda x:x['core_receipt_v2'].__setitem__('terminal_unknown',True),
        lambda x:x['core_receipt_v2']['source_before']['interval_point_oracle.py'].__setitem__('sha256','0'*64)]
    errors=[]
    for i,change in enumerate(mutations):
        bad=copy.deepcopy(proof);change(bad)
        errors.append(reject(lambda bad=bad,i=i:bind.core_qualification(bad,src,work('core_proof_bad_'+str(i)))))
    bad=copy.deepcopy(proof);bad['adapter_receipt']['protocol_identity']['sha256']='0'*64
    errors.append(reject(lambda:bind.adapter_qualification(bad,src,work('adapter_protocol_bad'))))
    return dict(rejections=errors)


def answer_classification():
    b,d,ids,src,proof=prepared()
    ref=bind.exact_reference(b,d,ids,work('answer_ref'))
    for kind in ('derivative_uncertain','round_budget'):
        z=fixture.answer(kind);bind.check_answer(z,b,ref,work('valid_'+kind))
        assert z['gap']==2 and not z['target_gap_met']
    changes=[
        lambda z:z.__setitem__('lower',F(3)),
        lambda z:z.__setitem__('target_gap_met',True),
        lambda z:z.__setitem__('termination','target_gap'),
        lambda z:z.__setitem__('initial_distribution_measured','false'),
        lambda z:z.__setitem__('bracket',(F(1),F(1)))]
    errors=[]
    for i,change in enumerate(changes):
        z=fixture.answer();change(z)
        errors.append(reject(lambda z=z,i=i:bind.check_answer(z,b,ref,work('answer_bad_'+str(i)))))
    return dict(non_target_states_preserve_bounds=True,rejections=errors)


def module_identity():
    source={k:source_bytes(ROLES[k]) for k in runner.CORE_SHA}
    refs={k:dict(path=str(ROOT/ROLES[k]),bytes=len(v),sha256=hashlib.sha256(v).hexdigest()) for k,v in source.items()}
    state=dict(work={})
    missing=reject(lambda:runner.load_core({'arithmetic':source['arithmetic']},refs,state))
    bad=copy.deepcopy(refs);bad['solver']['sha256']='0'*64
    mismatch=reject(lambda:runner.load_core(source,bad,state))
    module=runner.load_core(source,refs,state)
    assert callable(module.solve) and module.__frozen_source_sha256__==runner.CORE_SHA['solver']
    prior=dict((n,sys.modules[n]) for n in runner.CORE_MODULES.values())
    existing=reject(lambda:runner.load_core(source,refs,state))
    assert all(sys.modules[n] is obj for n,obj in prior.items())
    WORK.append(dict(label='module_registry',work=state['work']))
    return dict(rejections=[missing,mismatch,existing],module_groups_completed=state['work']['module_groups_completed'],
                solver_function_calls=0)


def cli(kind):
    tag='cli_'+kind;directory=OUT/tag;directory.mkdir()
    stub=ROOT/'cli_stub.py';raw=source_bytes('cli_stub.py')
    spec=dict(path=str(stub),bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
    if kind=='identity_reject':spec['sha256']='0'*64
    protocol=dict(schema='hepta.interval-point.cli.synthetic.v1',request_id=tag,profile=runner.PROFILE,sources={'runner':spec})
    path=directory/'PROTOCOL.private.json';path.write_text(json.dumps(protocol,sort_keys=True)+'\n');raw=path.read_bytes()
    request=dict(request_id=tag,protocol_path=str(path),protocol_bytes=len(raw),protocol_sha256=hashlib.sha256(raw).hexdigest(),output_directory=str(directory/'output'))
    payload=(json.dumps(request,sort_keys=True)+'\n').encode();(directory/'REQUEST.private.json').write_bytes(payload)
    event=dict(kind=kind,operator_started=False,operator_terminal_confirmed=False,nested_terminal_unknown=True,
               timeout_seconds=CLI_TIMEOUT_SECONDS,reap_seconds=CLI_REAP_SECONDS,cleanup_errors=[])
    CLI_EVENTS.append(event);COUNTS['operator_CLI_attempted']+=1
    process=None;stdout=b'';stderr=b''
    start,usage0=time.monotonic(),resource.getrusage(resource.RUSAGE_CHILDREN)
    try:
        process=subprocess.Popen([sys.executable,'-B',str(ROOT/'interval_actual_operator.py')],
                                 stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        event['operator_started']=True
        stdout,stderr=process.communicate(payload,timeout=CLI_TIMEOUT_SECONDS)
        event['operator_terminal_confirmed']=type(process.returncode) is int
        event['operator_exit_code']=process.returncode
        COUNTS['operator_CLI_completed']+=1
    except BaseException as error:
        event['error_type']=type(error).__name__
        if isinstance(error,subprocess.TimeoutExpired):
            COUNTS['operator_CLI_timed_out']+=1
            stdout=error.output or b'';stderr=error.stderr or b''
        if process is None:
            event['nested_terminal_unknown']=False
        else:
            try:
                if process.poll() is None:process.kill()
            except BaseException as cleanup_error:
                event['cleanup_errors'].append(dict(stage='kill_owned_operator',error_type=type(cleanup_error).__name__))
            try:
                stdout,stderr=process.communicate(timeout=CLI_REAP_SECONDS)
                event['operator_terminal_confirmed']=type(process.returncode) is int
                event['operator_exit_code']=process.returncode
            except BaseException as cleanup_error:
                event['cleanup_errors'].append(dict(stage='bounded_reap',error_type=type(cleanup_error).__name__))
            event['nested_terminal_unknown']=True
            event['unknown_reason']='operator interruption does not reconcile independently sessioned child'
        raise
    finally:
        usage1=resource.getrusage(resource.RUSAGE_CHILDREN)
        event['observed_reaped_usage']=dict(cpu_user_seconds=usage1.ru_utime-usage0.ru_utime,
            cpu_system_seconds=usage1.ru_stime-usage0.ru_stime,peak_rss_kib=usage1.ru_maxrss)
        event['whole_tree_cost']=dict(wall_seconds=time.monotonic()-start,cpu_user_seconds=None,
            cpu_system_seconds=None,peak_rss_kib=None,complete_cost_available=False)
        (directory/'LAUNCH_STDOUT.txt').write_bytes(stdout);(directory/'LAUNCH_STDERR.private.txt').write_bytes(stderr)
    if kind=='artifact_inventory_reject':
        receipt_raw=stdout
        (directory/'FALLBACK_RECEIPT.private.json').write_bytes(receipt_raw)
        receipt_source='operator_stdout_fallback'
    else:
        with (directory/'output/OPERATOR_RECEIPT.private.json').open('rb') as handle:receipt_raw=handle.read(1048577)
        receipt_source='operator_private_receipt_file'
    if len(receipt_raw)>1048576:raise ValueError('nested receipt byte cap')
    receipt=json.loads(receipt_raw)
    reconciled=receipt.get('terminal_unknown') is False and (
        receipt.get('subprocess_started')==0 or receipt.get('child_terminal_confirmed') is True)
    event['nested_terminal_unknown']=not reconciled
    if reconciled:
        event['whole_tree_cost'].update(event['observed_reaped_usage'],complete_cost_available=True,
            scope='reaped sequential operator tree; peak RSS is cumulative child maximum')
    if kind=='success':
        result=json.loads((directory/'output/INTERVAL_RESULTS.public.json').read_text())
        assert process.returncode==0 and receipt['status']=='completed' and receipt['child_terminal_confirmed'] is True
        assert result['synthetic_stub'] is True and result['actual_solver_runs']==0
        assert receipt['child_target_gap_met'] is False
    elif kind=='identity_reject':
        assert process.returncode==1 and receipt['status']=='failed' and receipt['subprocess_started']==0 and receipt['terminal_unknown'] is False
    else:
        assert process.returncode==1 and receipt['status']=='failed' and receipt['subprocess_started']==1
        assert receipt['child_terminal_confirmed'] is True and receipt['terminal_unknown'] is False
        assert receipt['artifact_inventory_completed'] is False
        assert any(e['name']=='INTERVAL_WITNESS.private.json' and e['error_type']=='IsADirectoryError'
                   for e in receipt['artifact_inventory_errors'])
        assert {e['name'] for e in receipt['receipt_write_errors']}=={'OPERATOR_RECEIPT.private.json','OPERATOR_COST.public.json'}
    return dict(exit_code=process.returncode,status=receipt['status'],subprocess_started=receipt['subprocess_started'],
                whole_child_cost=receipt['whole_child_cost'],receipt_source=receipt_source,
                artifact_inventory_errors=receipt['artifact_inventory_errors'],receipt_write_errors=receipt['receipt_write_errors'],
                receipt_sha256=hashlib.sha256(receipt_raw).hexdigest())


def main():
    started,cpu=time.monotonic(),time.process_time()
    before=records();cases=[]
    tests=[('complete_new_context_and_proofs',complete_context),
           ('ownership_profile_source_context_gates',context_faults),
           ('old_exact_terminal_and_identity_gates',old_reference_faults),
           ('qualification_receipt_gates',qualification_faults),
           ('bounded_uncertain_and_budget_semantics',answer_classification),
           ('frozen_module_identity_and_registry',module_identity),
           ('real_operator_CLI_stub_success',lambda:cli('success')),
           ('real_operator_CLI_identity_and_IO_rejections',lambda:dict(identity=cli('identity_reject'),inventory_and_writes=cli('artifact_inventory_reject')))]
    for name,fn in tests:
        COUNTS['cases_attempted']+=1
        try:
            detail=fn();cases.append(dict(name=name,status='passed',detail=detail));COUNTS['cases_passed']+=1
        except BaseException as error:
            cases.append(dict(name=name,status='failed',error_type=type(error).__name__,error=str(error),traceback=traceback.format_exc()))
    after=records()
    nested_unknown=any(e['nested_terminal_unknown'] for e in CLI_EVENTS)
    result=dict(schema='hepta.interval-point.adapter-controls.v1',
        status='passed' if before==after and COUNTS['cases_passed']==8 and not nested_unknown else 'failed',
        source_before=before,source_after=after,sources_unchanged=before==after,
        counts=COUNTS,cases=cases,work_traces=WORK,
        nested_terminal_unknown=nested_unknown,operator_CLI_lifecycle=CLI_EVENTS,
        actual_NPZ_reads=0,actual_solver_calls=0,old_solver_calls=0,model_forwards=0,
        actual_input_metadata_reads=0,candidate_constructions=0,prior_suites_rerun=0,
        scope='new synthetic metadata gates, one frozen core module import only, and three operator subprocess calls (two synthetic children, one prelaunch rejection); no real input reads',
        inner_cost=dict(wall_seconds=time.monotonic()-started,cpu_seconds=time.process_time()-cpu,
            peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            scope='nested test body; full child resource and nested CLI receipts retained'))
    print(json.dumps(result,sort_keys=True,indent=2,allow_nan=False))
    return 0 if result['status']=='passed' else 1


if __name__=='__main__':raise SystemExit(main())
