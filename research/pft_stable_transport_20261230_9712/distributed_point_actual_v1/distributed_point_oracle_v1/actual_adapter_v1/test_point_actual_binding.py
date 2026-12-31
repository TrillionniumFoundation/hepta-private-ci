"""New metadata, synthetic parser/decoder and real operator CLI controls only."""
from fractions import Fraction as F
import copy
import hashlib
import io
import json
from pathlib import Path
import resource
import subprocess
import sys
import time
import numpy as np
import point_actual_binding as sut
import point_actual_runner as runner

ROOT=Path(__file__).resolve().parent
OUT=ROOT/'binding_qualification_v1'
COUNTS={}
CASES=[]
BOUND=None
DOCS={}
IDS={}


def inc(key):COUNTS[key]=COUNTS.get(key,0)+1


def rejects(fn):
    try:fn()
    except (ValueError,KeyError):return
    raise AssertionError('required rejection absent')


def metadata_case(mutate=None):
    global BOUND
    docs=copy.deepcopy(DOCS);ids=copy.deepcopy(IDS);work={}
    if mutate:mutate(docs,ids)
    inc('metadata_calls_attempted')
    if mutate:
        rejects(lambda:sut.bind(docs,ids,work));inc('metadata_rejections_observed')
    else:
        BOUND=sut.bind(docs,ids,work);inc('metadata_calls_completed')
        assert BOUND['ownership']=={'worker_'+str(i):list(range(191*i,191*(i+1))) for i in range(4)}
    return {'work':work}


def ownership_context():
    assert BOUND is not None
    x=copy.deepcopy(BOUND['context_payload'])
    x['ownership']['worker_0'][0],x['ownership']['worker_1'][0]=x['ownership']['worker_1'][0],x['ownership']['worker_0'][0]
    assert sut.digest(x)!=BOUND['context']


def pair(q):
    q=F(q);return [str(q.numerator),str(q.denominator)]


def segment(lo,hi,a,b):return [pair(x) for x in (lo,hi,a,b)]


def envelope(kind):
    visible=[[segment(0,F(1,2),1,-1),segment(F(1,2),1,0,1)],[segment(0,1,0,0)]]
    if kind=='gap':visible[0][1][0]=pair(F(3,4))
    if kind=='discontinuity':visible[0][1][2]=pair(1)
    if kind=='slope':visible[0][1][3]=pair(-2)
    if kind=='noncanonical':visible[0][0][0]=['00','1']
    work={};inc('synthetic_envelope_calls_attempted')
    if kind=='valid':
        lines=sut.envelope_columns(visible,work,expected_columns=2)
        assert lines==(((F(1),F(-1)),(F(0),F(1))),((F(0),F(0)),))
        inc('synthetic_envelope_calls_completed')
    else:rejects(lambda:sut.envelope_columns(visible,work,expected_columns=2));inc('synthetic_envelope_rejections')
    return {'work':work}


def decoder(kind):
    array=np.array([F(1,2),-3,0],dtype='<f8')
    if kind=='dtype':array=array.astype('<f4')
    if kind=='nonfinite':array[0]=np.inf
    record={'dtype':'float64','shape':[3],'sha256':hashlib.sha256(array.astype('<f8').tobytes()).hexdigest()}
    if kind=='sha':record['sha256']='0'*64
    stream=io.BytesIO();values={'w':array}
    if kind=='roster':values['extra']=np.array([1],dtype='<i8')
    np.savez(stream,**values);inc('synthetic_NPZ_archives_created');work={}
    if kind=='valid':
        got=sut.load_w(stream.getvalue(),record,['w'],work)
        assert got==(F(1,2),F(-3),F(0)) and work['w_decode_attempted']==work['w_decode_completed']==1
        inc('synthetic_w_decoder_successes')
    else:rejects(lambda:sut.load_w(stream.getvalue(),record,['w'],work));inc('synthetic_w_decoder_rejections')
    return {'work':work}


def snapshot_rejection():
    path=OUT/'mutated_snapshot.json';path.write_text('{"changed":true}')
    state={'file_read_ledger':[],'work':dict.fromkeys(['file_reads_attempted','file_reads_completed','python_bytes_read','coefficient_raw_byte_reads'],0)}
    ref={'path':str(path),'bytes':path.stat().st_size,'sha256':'0'*64}
    rejects(lambda:runner.read_ref('synthetic_metadata',ref,state))
    assert state['work']['file_reads_attempted']==1 and state['work']['file_reads_completed']==0
    return state


def cli(kind):
    tag='cli_'+kind;directory=OUT/tag;directory.mkdir()
    stub=ROOT/'cli_stub.py';raw=stub.read_bytes()
    spec={'path':str(stub),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
    if kind=='identity_reject':spec['sha256']='0'*64
    protocol={'schema':'hepta.point-cli.synthetic.v1','request_id':tag,'profile':runner.PROFILE,'sources':{'runner':spec}}
    path=directory/'PROTOCOL.private.json';path.write_text(json.dumps(protocol,sort_keys=True)+'\n');raw=path.read_bytes()
    request={'request_id':tag,'protocol_path':str(path),'protocol_bytes':len(raw),'protocol_sha256':hashlib.sha256(raw).hexdigest(),'output_directory':str(directory/'output')}
    payload=(json.dumps(request,sort_keys=True)+'\n').encode();(directory/'REQUEST.private.json').write_bytes(payload)
    inc('operator_CLI_attempted')
    process=subprocess.run([sys.executable,'-B',str(ROOT/'point_actual_operator.py')],input=payload,capture_output=True)
    inc('operator_CLI_completed')
    (directory/'LAUNCH_STDOUT.txt').write_bytes(process.stdout);(directory/'LAUNCH_STDERR.private.txt').write_bytes(process.stderr)
    receipt=json.loads((directory/'output/OPERATOR_RECEIPT.private.json').read_text())
    if kind=='success':
        assert process.returncode==0 and receipt['status']=='completed' and receipt['child_terminal_confirmed'] is True
        result=json.loads((directory/'output/POINT_RESULTS.public.json').read_text())
        assert result['synthetic_stub'] and result['actual_solver_runs']==0
    else:
        assert process.returncode==1 and receipt['status']=='failed' and receipt['subprocess_started']==0 and receipt['terminal_unknown'] is False
    return {'exit_code':process.returncode,'status':receipt['status'],'subprocess_started':receipt['subprocess_started'],
            'whole_child_cost':receipt['whole_child_cost'],'receipt_sha256':hashlib.sha256((directory/'output/OPERATOR_RECEIPT.private.json').read_bytes()).hexdigest()}


def identities():
    names=['point_actual_binding.py','point_actual_runner.py','point_actual_operator.py','test_point_actual_binding.py','cli_stub.py','INPUTS_V1.private.json']
    out={}
    for name in names:
        raw=(ROOT/name).read_bytes();out[name]={'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
    return out


def main():
    global DOCS,IDS
    started,cpu=time.monotonic(),time.process_time();before=identities();input_records=[]
    IDS=json.loads((ROOT/'INPUTS_V1.private.json').read_text())['refs']
    for role,ref in IDS.items():
        if role=='coefficients':continue
        raw=Path(ref['path']).read_bytes()
        assert len(raw)==ref['bytes'] and hashlib.sha256(raw).hexdigest()==ref['sha256']
        DOCS[role]=sut.strict_json(raw);input_records.append({'role':role,'bytes':len(raw),'sha256':ref['sha256']})
    tests=[
        ('complete_restored_source_closure',lambda:metadata_case()),
        ('reject_ledger_unstable',lambda:metadata_case(lambda d,i:d['ledger_public'].__setitem__('bound_bytes_unchanged',False))),
        ('reject_prior_source_drift',lambda:metadata_case(lambda d,i:d['ledger_public']['bindings_after']['coefficient_npz'].__setitem__('sha256','0'*64))),
        ('reject_incomplete_exact_comparison',lambda:metadata_case(lambda d,i:d['ledger_public']['comparisons'][0].__setitem__('completed',False))),
        ('reject_final_envelope_mutation',lambda:metadata_case(lambda d,i:d['forward']['state']['visible'][0][0].__setitem__(2,['0','1']))),
        ('reject_physical_rows',lambda:metadata_case(lambda d,i:d['ledger_context']['rows'].__setitem__(0,5))),
        ('reject_head_basis',lambda:metadata_case(lambda d,i:d['global_manifest']['coefficient_arrays']['w'].__setitem__('sha256','0'*64))),
        ('reject_witness_raw_identity',lambda:metadata_case(lambda d,i:d['joint_public']['private_witness'].__setitem__('sha256','0'*64))),
        ('reject_ten_artifact_chain',lambda:metadata_case(lambda d,i:d['joint_request']['artifacts']['input'].__setitem__('sha256','0'*64))),
        ('reject_prior_geometry_incomplete',lambda:metadata_case(lambda d,i:d['joint_public']['file_audit']['exact_geometry_trace'].__setitem__('completed',False))),
        ('reject_inherited_c_disagreement',lambda:metadata_case(lambda d,i:d['joint_witness'].__setitem__('c',{'numerator_hex':'0x1','denominator_hex':'0x1'}))),
        ('reject_coefficient_pin',lambda:metadata_case(lambda d,i:i['coefficients'].__setitem__('sha256','0'*64))),
        ('ownership_changes_point_context',ownership_context)]
    tests += [('synthetic_envelope_'+k,lambda k=k:envelope(k)) for k in ('valid','gap','discontinuity','slope','noncanonical')]
    tests += [('synthetic_w_'+k,lambda k=k:decoder(k)) for k in ('valid','dtype','sha','roster','nonfinite')]
    tests += [('snapshot_hash_gate',snapshot_rejection),('real_CLI_stub_success',lambda:cli('success')),
              ('real_CLI_identity_rejection',lambda:cli('identity_reject'))]
    for name,fn in tests:
        inc('cases_attempted')
        try:
            detail=fn();CASES.append({'name':name,'status':'passed','detail':detail});inc('cases_passed')
        except BaseException as error:CASES.append({'name':name,'status':'failed','error_type':type(error).__name__,'error':str(error)})
    for role,ref in IDS.items():
        if role=='coefficients':continue
        raw=Path(ref['path']).read_bytes();assert len(raw)==ref['bytes'] and hashlib.sha256(raw).hexdigest()==ref['sha256']
    after=identities();unchanged=before==after
    result={'schema':'hepta.point-actual.binding-controls.v1','status':'passed' if unchanged and all(c['status']=='passed' for c in CASES) else 'failed',
        'source_before':before,'source_after':after,'source_input_identities_unchanged':unchanged,'counts':COUNTS,'cases':CASES,
        'input_metadata_bytes_read':2*sum(x['bytes'] for x in input_records),'input_metadata_identities':input_records,
        'expected_point_context':None if BOUND is None else BOUND['context'],
        'actual_coefficient_npz_reads':0,'actual_array_decodes':0,'actual_solver_calls':0,'old_solver_calls':0,'model_forwards':0,'candidate_constructions':0,
        'scope':'new metadata/synthetic decoder controls plus two subprocess stubs; existing core suite not rerun',
        'inner_cost':{'wall_seconds':time.monotonic()-started,'cpu_seconds':time.process_time()-cpu,
            'peak_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,'scope':'nested body excluding interpreter; complete child in wrapper'}}
    print(json.dumps(result,sort_keys=True,indent=2))
    return 0 if result['status']=='passed' else 1


if __name__=='__main__':raise SystemExit(main())

