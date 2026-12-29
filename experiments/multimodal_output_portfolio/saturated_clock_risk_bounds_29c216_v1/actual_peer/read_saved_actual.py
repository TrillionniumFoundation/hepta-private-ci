#!/usr/bin/env python3
"""Independent saved-evidence reader. No scientific/candidate module is imported.

Only exact arithmetic on original returned certificates is checked. No exp,
tanh, sqrt/isqrt, QP optimizer, risk evaluator, or qualification is called.
"""
from collections import Counter, namedtuple
from fractions import Fraction as F
from pathlib import Path
import base64
import hashlib
import json
import os
import resource
import stat
import time
import traceback
import zipfile
import zlib

HERE = Path(__file__).resolve().parent
ACTUAL = Path('/workspace/scratch/29c21622cfa1/root_saturated_clock_risk_actual_v1')
SOURCE = Path('/workspace/scratch/29c21622cfa1/ndu_saturated_clock_risk_bounds_v1')
PEER = Path('/workspace/scratch/29c21622cfa1/repo_audit_saturated_clock_risk_source_peer_v1')
ARCHIVE = 'risk_bounds_first_v1.original.zip'
RECEIPT = 'risk_bounds_first_v1.RECEIPT.json'
ARCHIVE_PIN = {'bytes':7286965,'sha256':'4cdc951b6756738617ac595233ddf50fe71f8788f2da228e38952513e2c71a4d'}
RECEIPT_PIN = {'bytes':8347,'sha256':'7ec522bcfbfd6115801248afa8c14d9dffacc45dc58d3f921f54ed0cc64f128b'}
MF_SHA = '498120a1a256c2badea97157ba48463e6485068250bff87ef6a25005585d391f'
ENTRY_SHA = '1339d6d00098265954f1d2e2aa4d7f0173c66bc6ea8592bf146db74f3ab758f6'
JOB = '1a2b93706da-49c7-11db'
KEY = 'ndu-saturated-clock-risk-rog-first-29c21622-v1'
REMOTE = '/home/qian-qi/work/ndu-saturated-clock-risk-29c21622-v1'
I = namedtuple('SavedInterval', 'lo hi')
SCALE = 1 << 192
CHECKS = []
READS = []


def pin(b):
    return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}


def check(name, truth):
    CHECKS.append({'name':name,'passed':bool(truth)})
    if not truth:
        raise ValueError(name)


def canonical(v):
    return (json.dumps(v,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()


def put(name, value):
    b = value if isinstance(value,bytes) else canonical(value)
    p = HERE / name
    p.parent.mkdir(parents=True,exist_ok=True)
    with p.open('xb') as f:
        f.write(b); f.flush(); os.fsync(f.fileno())
    if p.read_bytes() != b:
        raise IOError('Audit output byte readback: '+name)
    return {'path':str(p),**pin(b)}


def read(path):
    b = path.read_bytes()
    READS.append({'path':str(path),**pin(b)})
    return b


def decode(v, depth=0):
    if depth > 96:
        raise ValueError('Saved typed depth')
    if type(v) is dict:
        if set(v)=={'$fraction'}:
            a=v['$fraction']
            if type(a) is not list or len(a)!=2 or any(type(x) is not str or len(x)>11000 for x in a):
                raise ValueError('Fraction schema')
            n,d=map(int,a); q=F(n,d)
            if d<=0 or (q.numerator,q.denominator)!=(n,d):
                raise ValueError('Canonical Fraction')
            return q
        if set(v)=={'$interval'}:
            x=[decode(x,depth+1) for x in v['$interval']]
            if len(x)!=2 or any(type(y) is not F for y in x) or x[0]>x[1]:
                raise ValueError('Interval schema')
            return I(*x)
        if set(v) in ({'$tuple'},{'$list'}):
            k=next(iter(v)); x=v[k]
            if type(x) is not list:
                raise ValueError('Sequence schema')
            a=[decode(x,depth+1) for x in x]
            return tuple(a) if k=='$tuple' else a
        if '$rejected_float_hex' in v:
            raise ValueError('No floating scientific value expected in this actual run')
        return {k:decode(x,depth+1) for k,x in v.items()}
    if v is None or type(v) in (str,int,bool):
        return v
    raise ValueError('Untagged typed value')


def encode(v):
    if type(v) is F:
        return {'$fraction':[str(v.numerator),str(v.denominator)]}
    if type(v) is I:
        return {'$interval':[encode(v.lo),encode(v.hi)]}
    if type(v) is tuple:
        return {'$tuple':[encode(x) for x in v]}
    if type(v) is list:
        return {'$list':[encode(x) for x in v]}
    if type(v) is dict:
        return {k:encode(x) for k,x in v.items()}
    if v is None or type(v) in (str,int,bool):
        return v
    raise ValueError('Unexpected decoded value')


def unwrap(x):
    if 'response' in x:
        x=x['response']
    elif 'result' in x:
        x=x['result']
    if x.get('isError') is True:
        raise ValueError('Original tool error')
    blocks=[r for r in x['content'] if r['type']=='text']
    if len(blocks)!=1:
        raise ValueError('One complete text response required')
    return json.loads(blocks[0]['text'])


def dot(a,b):
    return sum((x*y for x,y in zip(a,b)),F(0))


def display(q):
    return {'fraction':[str(q.numerator),str(q.denominator)],
            'display_approximation_only':repr(float(q))}


def main():
    begun=time.monotonic()
    resource.setrlimit(resource.RLIMIT_CPU,(45,50))
    resource.setrlimit(resource.RLIMIT_AS,(536870912,536870912))
    controls={}
    for name in ('START.original.json','STATUS_001.original.json','LOGS_001.original.json',
                 'RECEIPT_INFO.original.json','RECEIPT_READ.original.json'):
        b=read(ACTUAL/name); put('originals/'+name,b); controls[name]=json.loads(b)
    start=unwrap(controls['START.original.json'])
    status=unwrap(controls['STATUS_001.original.json'])
    logs=unwrap(controls['LOGS_001.original.json'])
    request=controls['START.original.json']['request']
    check('normal.actual_job_key_launch',start['job']['id']==JOB and start['job']['idempotency_key']==KEY
          and start['launch']['ok'] is True and start['reused'] is False)
    check('normal.original_request',request['host']=='rog' and request['idempotency_key']==KEY
          and request['executable']=='/usr/bin/python3.14' and request['cwd']==REMOTE
          and request['args']==['-B',REMOTE+'/single_file_entry.py','--work-root',REMOTE]
          and request['timeout_seconds']==180 and request['cpu_quota_percent']==100
          and request['memory_max_bytes']==805306368)
    check('normal.complete_success',status['job_id']==logs['job_id']==JOB and status['state']=='succeeded'
          and status['exit_code']==0 and status['output_complete'] is True and status['output_durable'] is True
          and status['terminal_publication_confirmed'] is True and status['timed_out'] is False
          and status['cancelled'] is False and status['automatic_retry'] is False)
    streams={}
    for k,n in (('stdout',1368),('stderr',0)):
        row=logs[k]; b=bytes.fromhex(row['bytes_hex']); text=row['text']
        alternatives=[text.encode()]
        try:
            alternatives.append(json.loads('"'+text+'"').encode())
        except (ValueError,UnicodeError):
            pass
        check('normal.full_'+k,len(b)==n==row['size']==row['next_offset'] and row['offset']==0
              and row['eof'] is True and b in alternatives
              and status['log_bytes'][k]=={'seen':n,'stored':n}
              and status['log_synced'][k] is True and status['log_truncated'][k] is False
              and status['log_errors'][k] is None)
        streams[k]=b; put('originals/NORMAL_'+k+'.original',b)
    stdout=json.loads(streams['stdout'])
    rb=read(ACTUAL/RECEIPT); check('receipt.original_identity',pin(rb)==RECEIPT_PIN)
    rr=unwrap(controls['RECEIPT_READ.original.json']); ri=unwrap(controls['RECEIPT_INFO.original.json'])
    check('receipt.independent_H_original',base64.b64decode(rr['data_base64'],validate=True)==rb
          and rr['offset']==0 and rr['next_offset']==rr['size']==len(rb) and rr['eof'] is True
          and rr['chunk_sha256']==RECEIPT_PIN['sha256'] and rr['version']==ri['version']
          and ri['sha256']==RECEIPT_PIN['sha256'] and ri['size']==len(rb))
    put('originals/'+RECEIPT,rb); receipt=json.loads(rb)
    check('receipt.final_conjunction',receipt['passed'] is True and receipt['failure'] is None
          and receipt['finalization_errors']==[] and receipt['normal_must_succeed'] is True
          and receipt['no_auto_retry'] is True and receipt['source_manifest_sha256']==MF_SHA
          and stdout['passed'] is True and stdout['failure'] is None and stdout['finalization_errors']==[]
          and {k:stdout['receipt'][k] for k in ('bytes','sha256')}==RECEIPT_PIN
          and stdout['receipt']['path']==REMOTE+'/'+RECEIPT)
    ab=read(ACTUAL/ARCHIVE); check('archive.whole_original_identity',pin(ab)==ARCHIVE_PIN)
    expected={r['name']:r for r in receipt['archive']['members']}
    check('archive.receipt_whole_pin',receipt['archive']['archive']==dict(ARCHIVE_PIN,name=ARCHIVE)
          and stdout['archive']==dict(ARCHIVE_PIN,name=ARCHIVE)
          and receipt['archive']['full_sha_crc_eof'] is True)
    members={}; archive_rows=[]
    with zipfile.ZipFile(ACTUAL/ARCHIVE) as z:
        infos=z.infolist(); names=[i.filename for i in infos]
        check('archive.exact_26_members',len(names)==len(set(names))==len(expected)==26 and set(names)==set(expected))
        for info in infos:
            name=info.filename
            check('archive.safe_member:'+name,not info.flag_bits&1 and not Path(name).is_absolute()
                  and '..' not in Path(name).parts and stat.S_ISREG(info.external_attr>>16)
                  and info.compress_type==zipfile.ZIP_STORED)
            with z.open(info) as f:
                b=f.read(); eof=f.read(1)
            check('archive.member_SHA_CRC_EOF:'+name,pin(b)=={k:expected[name][k] for k in ('bytes','sha256')}
                  and (zlib.crc32(b)&0xffffffff)==info.CRC==expected[name]['crc32'] and eof==b'')
            members[name]=b; archive_rows.append({'name':name,**pin(b),'crc32':info.CRC})
    fm=json.loads(members['FILE_MANIFEST.json'])
    check('archive.manifest_nonself_exact',set(r['name'] for r in fm['members'])==set(members)-{'FILE_MANIFEST.json'}
          and fm['bytes']==sum(len(members[r['name']]) for r in fm['members'])
          and all(pin(members[r['name']])=={k:r[k] for k in ('bytes','sha256')} for r in fm['members']))
    check('archive.raw_total',sum(map(len,members.values()))==receipt['archive']['raw_bytes'])
    put('ARCHIVE_MEMBER_REVIEW.json',{'archive':ARCHIVE_PIN,'members':archive_rows,'full_SHA_CRC_EOF':True})
    mf=json.loads(members['SOURCE_MANIFEST.original.json'])
    check('source.frozen_manifest',hashlib.sha256(members['SOURCE_MANIFEST.original.json']).hexdigest()==MF_SHA
          and members['SOURCE_MANIFEST.original.json']==read(SOURCE/'SOURCE_MANIFEST.json'))
    for row in mf['members']:
        b=members['source_originals/'+row['name']]
        check('source.original_member:'+row['name'],pin(b)=={k:row[k] for k in ('bytes','sha256')}
              and b==read(SOURCE/row['name']))
    result=json.loads(members['RESULT.json']); saved_rb=json.loads(members['READBACK.json'])
    before=json.loads(members['SOURCE_BEFORE.json']); after=json.loads(members['SOURCE_AFTER.json'])
    prep=json.loads(members['ENTRY_SOURCE_PREPARATION.original.json']); req=json.loads(members['REQUEST.json'])
    check('source.before_after_all_layers',before==after==receipt['source_before']==receipt['source_after']
          ==result['source_before']==result['source_after'] and before['manifest']==pin(members['SOURCE_MANIFEST.original.json'])
          and before['members']==mf['members'])
    check('entry.same_source_and_output',prep['passed'] is True and prep['failure'] is None and prep['same_process'] is True
          and prep['no_retry'] is True and prep['mathematical_calls']==0 and prep['entry']=={'bytes':101888,'sha256':ENTRY_SHA}
          and prep['manifest_sha256']==MF_SHA and prep['output']==REMOTE+'/risk_bounds_first_v1'
          and req['output']==prep['output'] and req['source_manifest_sha256']==MF_SHA
          and prep['source_directory']==REMOTE+'/saturated_risk_source_v1'
          and prep['members']==mf['members']+[{'name':'SOURCE_MANIFEST.json',**pin(members['SOURCE_MANIFEST.original.json'])}])
    check('result.original_success',result['body_returned'] is True and result['passed_before_archive'] is True
          and result['failure'] is None and result['finalization_errors']==[]
          and result['final_pass_requires_sibling_receipt_and_normal_exit_zero'] is True
          and result['full_return']=={'name':'FULL_RETURN.json',**pin(members['FULL_RETURN.json'])})
    for n in ('RESULT.json','READBACK.json','ENTRY_SOURCE_PREPARATION.original.json','REQUEST.json','INPUT_MATRIX.json',
              'SOURCE_BEFORE.json','SOURCE_AFTER.json','SOURCE_MANIFEST.original.json','FILE_MANIFEST.json','ENVIRONMENT.json'):
        put('originals/'+n,members[n])

    decoded={n:decode(json.loads(members[n])) for n in ('CALLS.json','RECORD_INDEX.json','FULL_RETURN.json','INPUT_MATRIX.json')}
    for n,v in decoded.items():
        check('typed.control_roundtrip:'+n,canonical(encode(v))==members[n])
    calls=decoded['CALLS.json']; index=decoded['RECORD_INDEX.json']; full=decoded['FULL_RETURN.json']; matrix=decoded['INPUT_MATRIX.json']
    journal=members['TRACE.jsonl']; offset=0; records={}; values={}
    for j,row in enumerate(index,1):
        b=journal[offset:offset+row['bytes']]; d=json.loads(b); v=decode(d['value'])
        check('trace.record:'+str(j),row['sequence']==j and row['offset']==offset and pin(b)=={k:row[k] for k in ('bytes','sha256')}
              and d['sequence']==j and all(d[k]==row[k] for k in ('case','role','event'))
              and canonical(dict(d,value=encode(v)))==b)
        offset+=len(b); records[j]=d; values[j]=v
    check('trace.full_EOF_and_counts',offset==len(journal)==4315230 and len(index)==2218
          and saved_rb==result['readback'] and saved_rb['records']==2218 and saved_rb['bytes']==len(journal)
          and saved_rb['file']==pin(journal) and saved_rb['full_typed_sha_eof'] is True)
    def saved(row, role=None):
        j=row['sequence']
        check('trace.reference:'+str(j),row==index[j-1] and (role is None or row['role']==role))
        return values[j]
    role_counts={}; per_case=Counter(); return_map={}
    for i,c in enumerate(calls,1):
        rq=saved(c['request'],c['role']); rec=records[c['request']['sequence']]
        check('call.request_identity:'+str(i),c['id']==i and rec['call_id']==i and c['request']['event']=='request'
              and c['attempted'] is True and c['case']==rec['case'])
        rc=role_counts.setdefault(c['role'],dict(requested=0,attempted=0,returned=0,retained=0,expected_exceptions=0))
        rc['requested']+=1; rc['attempted']+=int(c['attempted']); per_case[(c['case'],c['role'])]+=1
        if c['returned']:
            v=saved(c['return'],c['role']); return_map[i]=(c,rq,v)
            check('call.complete_return:'+str(i),c['retained'] is True and c['expected_exception'] is None
                  and c['return']['sequence']>c['request']['sequence'] and c['return']['event']=='return'
                  and records[c['return']['sequence']]['call_id']==i and 'exception' not in c)
        else:
            e=saved(c['failure'],c['role'])
            check('call.only_predeclared_rejection:'+str(i),c['role']=='risk' and c['case']=='R06'
                  and c['retained'] is False and c['expected_exception']=='ValueError'
                  and c['expected_exception_retained'] is True and e==c['exception']
                  and e['type']=='ValueError' and e['operator_returned_before_error'] is False
                  and 'zero lower sqrt' in e['message'] and records[c['failure']['sequence']]['call_id']==i)
        for k in ('returned','retained'): rc[k]+=int(c[k])
        rc['expected_exceptions']+=int(c.get('expected_exception_retained',False))
    check_records=[r for r in records.values() if r['event']=='check']
    check('trace.all_31_saved_assertions',len(check_records)==31 and all(values[r['sequence']]['passed'] is True for r in check_records))
    observed=dict(requested=len(calls),attempted=sum(c['attempted'] for c in calls),returned=sum(c['returned'] for c in calls),
                  retained=sum(c['retained'] for c in calls),expected_exceptions=sum(c.get('expected_exception_retained',False) for c in calls),
                  roles=role_counts,checks=len(check_records),records=len(index),journal_bytes=len(journal))
    check('actual.all_count_layers',observed==result['counts']==receipt['counts']==stdout['counts']==full['counts_before_final_return'])
    check('actual.fixed_role_counts',{k:v['requested'] for k,v in role_counts.items()}==
          dict(matrix=1,case=6,qp=133,risk=266,sqrt=227,exp=452,startup=8)
          and observed['returned']==observed['retained']==1092 and observed['expected_exceptions']==1)
    check('matrix.same_original',full['passed'] is True and full['semantic_cases']==6 and full['matrix']==matrix)
    matrix_calls=[x for x in return_map.values() if x[0]['role']=='matrix']
    check('matrix.trace_return',len(matrix_calls)==1 and matrix_calls[0][2]==matrix)
    cases={v['id']:v for c,rq,v in return_map.values() if c['role']=='case'}
    check('cases.all_original_returns',tuple(cases)==('R01','R02','R03','R04','R05','R06')
          and tuple(cases.values())==full['case_results']
          and [r['id'] for r in matrix['cases']]==list(cases))

    interval_calls=[]; qp_rows=[]
    for call,rq,v in return_map.values():
        key=str(call['id']); role=call['role']
        if role=='sqrt':
            s=rq['s']; m=v['integer_root']; n=v['integer_floor']; x=v['root']
            check('sqrt.saved_integer_certificate:'+key,v['s']==s and rq['bits']==v['bits']==192
                  and n*s.denominator<=s.numerator*SCALE*SCALE<(n+1)*s.denominator
                  and m*m<=n<(m+1)*(m+1) and x.lo==F(m,SCALE)
                  and v['exact']==(m*m*s.denominator==s.numerator*SCALE*SCALE)
                  and x.hi==(x.lo if v['exact'] else F(m+1,SCALE))
                  and x.lo*x.lo<=s<=x.hi*x.hi and v['squared_endpoints']==(x.lo*x.lo,x.hi*x.hi))
        elif role=='exp':
            check('exp.saved_positive_enclosure_schema:'+key,type(v) is I and 0<rq['x']<=64 and 1<=v.lo<=v.hi)
        elif role=='qp':
            f=rq['fields']; a,d,k,u=f['marginal'],f['curvature'],f['resource'],f['upper']; r=v['continuous_rates']; mu=v['resource_shadow_price']
            check('qp.frozen_domain:'+key,rq['class']=='allocator.Problem' and f['activation_fee']==v['activation_fee']==0
                  and 1<=len(a)<=4 and len(a)==len(d)==len(k)==len(u)==len(r)
                  and all(x>0 for x in d+k) and all(x>=0 for x in u)
                  and all(type(x) is F and max(abs(x.numerator).bit_length(),x.denominator.bit_length())<=256
                          for x in a+d+k+u+(f['budget'],f['activation_fee'])))
            used=dot(k,r); grad=tuple(ai-di*ri-mu*ki for ai,di,ri,ki in zip(a,d,r,k))
            check('qp.saved_KKT:'+key,mu>=0 and used<=f['budget'] and mu*(f['budget']-used)==0
                  and all(0<=ri<=ui for ri,ui in zip(r,u))
                  and all(ui==0 or ((ri!=0 or gi<=0) and (ri!=ui or gi>=0) and (not 0<ri<ui or gi==0))
                          for ri,ui,gi in zip(r,u,grad))
                  and v['kkt']==dict(used=used,budget_slack=f['budget']-used,reduced_gradients=grad,passed=True))
            obj=sum((ai*ri-di*ri*ri/2 for ai,di,ri in zip(a,d,r)),F(0))
            dual=mu*f['budget']+sum(((ai-mu*ki)*ri-di*ri*ri/2 for ai,ki,di,ri in zip(a,k,d,r)),F(0))
            check('qp.saved_primal_dual_value:'+key,obj==dual==v['continuous_gross_value']>=0
                  and v['activate']==(obj>0) and v['net_improvement_over_idle']==obj
                  and v['chosen_rates']==(r if obj>0 else tuple(F(0) for _ in r)))
            qp_rows.append({'call_id':call['id'],'case':call['case'],'original_return':call['return'],
                            'primal_and_dual_exact':encode(obj),'saved_KKT_verified':True,'new_optimization':False})
        elif role=='risk':
            s,A=v['energy'],v['scale']; g,gp=v['g'],v['gp']
            check('risk.request_and_domain:'+key,rq=={'energy':s,'scale':A} and 0<=s<=1024 and 0<=A<=1 and v['bits']==192
                  and -A<=g.lo<=g.hi<=0 and -A<=gp.lo<=gp.hi<=0
                  and v['exp_source_sha256']=='89c0c229ce064242f06ff9100d3e4df8719c73ae4f058f51e3bbae6c5eed1344')
            if v['branch']=='analytic_zero_scale':
                check('risk.exact_zero_scale:'+key,A==0 and g==gp==I(F(0),F(0)) and v['sqrt'] is None and v['exp_endpoints']==())
            elif v['branch']=='analytic_zero_energy':
                check('risk.exact_zero_energy:'+key,s==0 and A>0 and g==I(F(0),F(0)) and gp==I(-A,-A)
                      and v['gpp_at_zero']==F(4,3)*A and v['sqrt'] is None and v['exp_endpoints']==())
            else:
                check('risk.positive_branch:'+key,v['branch']=='positive_energy' and s>0 and A>0)
                sq=saved(v['sqrt_return'],'sqrt'); x=sq['root']; ep=v['exp_endpoints']; ee=v['exponential']
                check('risk.sqrt_and_exp_originals:'+key,sq==v['sqrt'] and sq['s']==s and x.lo>0 and len(ep)==2
                      and ep[0]['argument']==2*x.lo and ep[1]['argument']==2*x.hi
                      and saved(ep[0]['receipt'],'exp')==ep[0]['returned'] and saved(ep[1]['receipt'],'exp')==ep[1]['returned']
                      and ee==I(ep[0]['returned'].lo,ep[1]['returned'].hi)
                      and call['request']['sequence']<v['sqrt_return']['sequence']<ep[0]['receipt']['sequence']
                      <ep[1]['receipt']['sequence']<call['return']['sequence'])
                t,c,prod,dp=v['tanh'],v['sech_squared'],v['product'],v['phi_prime']
                check('risk.saved_interval_algebra:'+key,0<=t.lo<=t.hi<=1 and 0<=c.lo<=c.hi<=1
                      and t.lo<=(ee.lo-1)/(ee.lo+1) and t.hi>=(ee.hi-1)/(ee.hi+1)
                      and c.lo<=1-t.hi*t.hi and c.hi>=1-t.lo*t.lo
                      and prod.lo<=t.lo*c.lo and prod.hi>=t.hi*c.hi
                      and 0<=dp.lo<=dp.hi<=1 and dp.lo<=max(F(0),prod.lo/x.hi) and dp.hi>=min(F(1),prod.hi/x.lo))
                gr,gpr=v['g_raw'],v['gp_raw']
                ga=(-A*min(s,F(1)),-A*max(F(0),s-F(2,3)*s*s))
                gpa=(-A,min(F(0),-A+F(4,3)*A*s))
                check('risk.saved_negative_sign_and_meet:'+key,gr.lo<=-A*t.hi*t.hi and gr.hi>=-A*t.lo*t.lo
                      and gpr.lo<=-A*dp.hi and gpr.hi>=-A*dp.lo
                      and v['analytic_intersections']=={'g':ga,'gp':gpa}
                      and g==I(max(gr.lo,ga[0]),min(gr.hi,ga[1])) and gp==I(max(gpr.lo,gpa[0]),min(gpr.hi,gpa[1])))
            interval_calls.append({'call_id':call['id'],'case':call['case'],'branch':v['branch'],
                                   'energy':encode(s),'scale':encode(A),'g':encode(g),'gp':encode(gp),
                                   'original_return':call['return'],'new_primitive_evaluation':False})
        elif role=='startup':
            lo,hi=rq['bounds']; K=rq['fee']
            expected='certified_idle' if hi<=K else 'certified_positive_candidate' if lo>K else 'unresolved'
            check('startup.saved_once_fee:'+key,v['valid'] is True and v['bounds']==rq['bounds'] and v['fee']==K
                  and v['decision']==expected and v['net_bounds']==(max(F(0),lo-K),max(F(0),hi-K)) and v['tie_rule']=='idle')

    summaries=[]
    for spec in matrix['cases']:
        name=spec['id']; value=cases[name]
        call=next(c for c,rq,v in return_map.values() if c['role']=='case' and c['case']==name)
        check('case.request_before_complete_return:'+name,saved(call['request'])==spec
              and all(r['sequence']>call['return']['sequence'] for r in check_records if r['case']==name))
        if name=='R06':
            check('R06.fixed_coarse_not_actual_solver',value['coarse_bounds']==(F(3,65536),F(1,8))
                  and value['actual_solver_bounds_used_for_these_three_decisions'] is False
                  and tuple(x['decision'] for x in value['decisions'])==('certified_positive_candidate','unresolved','certified_idle')
                  and tuple(x['fee'] for x in value['decisions'])==(F(1,65536),F(1,16),F(1,8)))
            pre=value['rejection_call_prefix']
            check('R06.complete_expected_prefix',len(pre)==2 and [x['role'] for x in pre]==['risk','sqrt']
                  and pre[0]['expected_exception_retained'] is True and pre[0]['returned'] is False
                  and pre[1]['returned'] is True and pre[1]['retained'] is True
                  and saved(pre[1]['return'])['root']==I(F(0),F(1,1<<192))
                  and saved(pre[1]['return'])['s']==F(1,1<<386)
                  and not any(c['role']=='exp' and c['case']=='R06' for c in calls))
            summaries.append({'id':name,'original':encode(value),'readback_not_new_case_execution':True}); continue
        p=value['problem']; check('case.same_frozen_problem:'+name,p==spec['problem'])
        lo,hi=value['proved_global_bounds']; check('case.global_order_and_gap:'+name,0<=lo<=hi and value['gap']==hi-lo
                                                and value['startup']['bounds']==(lo,hi) and value['startup']['fee']==p['K'])
        if name in ('R01','R02'):
            check('case.exact_degenerate:'+name,(lo,hi)==(F(13,72),F(13,72)) and value['candidate_rates']==(F(1,2),F(1,3))
                  and saved(value['qp_return'],'qp')==value['qp'] and saved(value['risk_return'],'risk')==value['risk'])
        else:
            rows=value['rows']; grid=value['grid']; n=65 if name=='R04' else 33
            domain=min(dot(p['v'],p['u']),p['B']*max(v/k for v,k,u in zip(p['v'],p['k'],p['u']) if u>0))
            check('case.complete_original_grid:'+name,len(rows)==len(grid)==n and grid[0]==0 and grid[-1]==domain==value['domain_upper']
                  and all(grid[j]-grid[j-1]==domain/(n-1) for j in range(1,n)))
            lowers=[F(0)]
            for j,row in enumerate(rows):
                label=name+'.'+str(j); rg=row['grid_risk']; rr=row['candidate_risk']; qp=row['qp']; r=qp['continuous_rates']
                check('grid.original_return_links:'+label,row['index']==j and row['anchor']==grid[j]
                      and saved(row['grid_risk_return'],'risk')==rg and saved(row['candidate_risk_return'],'risk')==rr
                      and saved(row['qp_return'],'qp')==qp and rg['energy']==grid[j]
                      and row['marginal']==tuple(a+rg['gp'].hi*v for a,v in zip(p['a'],p['v'])))
                q=dot(p['a'],r)-sum((d*x*x/2 for d,x in zip(p['d'],r)),F(0)); en=dot(p['v'],r)
                bound=(q+rr['g'].lo,q+rr['g'].hi)
                check('grid.saved_feasible_lower_and_dual:'+label,en==row['candidate_energy']==rr['energy'] and 0<=en<=domain
                      and q==row['candidate_quadratic'] and bound==row['true_candidate_bounds']
                      and row['dual']['coordinates']==r and row['dual']['upper']==qp['continuous_gross_value']
                      and row['c_upper']==rg['g'].hi-grid[j]*rg['gp'].lo
                      and row['node_upper']==row['c_upper']+row['dual']['upper'])
                lowers.append(bound[0])
            if value['extra_witness'] is not None:
                w=value['extra_witness']; r=w['rates']; rr=w['risk']
                q=dot(p['a'],r)-sum((d*x*x/2 for d,x in zip(p['d'],r)),F(0))
                check('R04.saved_witness_identity_feasibility',r==spec['extra_feasible_witness']==(F(1,16),)
                      and dot(p['k'],r)==w['used']<=p['B'] and all(0<=x<=u for x,u in zip(r,p['u']))
                      and saved(w['risk_return'],'risk')==rr and rr['energy']==dot(p['v'],r)
                      and w['true_bounds']==(q+rr['g'].lo,q+rr['g'].hi) and w['true_bounds'][0]>=F(3,65536))
                lowers.append(w['true_bounds'][0])
            M=F(4,3)*p['A']; delta=domain/(2*(n-1)); remainder=M*delta*delta/2
            cells=tuple(rows[j]['c_upper']+rows[j+1]['dual']['upper'] for j in range(n-1))
            qupper=sum((max(F(0),a)**2/(2*d) for a,d in zip(p['a'],p['d'])),F(0))
            check('case.saved_envelope_composition:'+name,value['M']==M and value['radius']==delta
                  and value['grid_remainder']==remainder and value['node_max']==max(r['node_upper'] for r in rows)
                  and value['grid_upper']==value['node_max']+remainder and value['cell_uppers']==cells
                  and value['cell_upper']==max(cells) and value['quadratic_upper']==qupper
                  and hi==min(value['grid_upper'],value['cell_upper'],qupper) and lo==max(lowers)
                  and value['chi']==1-M*sum((v*v/d for v,d in zip(p['v'],p['d'])),F(0)))
            if name=='R04':
                check('R04.zero_anchor_counterexample',rows[0]['qp']['continuous_rates']==(F(0),)
                      and lo>p['K'] and value['chi']==F(-1,3))
            if name=='R05': check('R05.true_zero_global',(lo,hi)==(F(0),F(0)))
        summaries.append({'id':name,'problem_original':encode(p),'global_bounds_original':encode((lo,hi)),
                          'display_bounds_only':[display(lo),display(hi)],'gap_original':encode(hi-lo),
                          'startup_original':encode(value['startup']),
                          'best_original_candidate':encode(value.get('best_lower_rates',value.get('candidate_rates'))),
                          'best_original_candidate_index':value.get('best_lower_index'),
                          'fixed_grid_nodes':len(value.get('grid',())),
                          'original_case_return':call['return'],'readback_not_new_case_execution':True})
    check('cases.original_QP_split',[per_case[(x,'qp')] for x in cases]==[1,1,33,65,33,0])
    check('risk.actual_zero_branches',sum(r['branch']=='positive_energy' for r in interval_calls)==226
          and len(interval_calls)==265 and role_counts['sqrt']['retained']==227 and role_counts['exp']['retained']==452)
    check('resource.saved_actual_within_contract',float.fromhex(receipt['wall_seconds_hex'])<140
          and float.fromhex(result['usage']['user_cpu_seconds_hex'])+float.fromhex(result['usage']['system_cpu_seconds_hex'])<120
          and result['usage']['max_rss_kib_linux']*1024<536870912
          and len(ab)+len(rb)<=26214400 and receipt['archive']['raw_bytes']+len(ab)+len(rb)+3*(1<<20)<=67108864)
    check('read_only.original_archive_receipt_unchanged',pin((ACTUAL/ARCHIVE).read_bytes())==ARCHIVE_PIN
          and pin((ACTUAL/RECEIPT).read_bytes())==RECEIPT_PIN)
    put('CASE_RESULTS_EXACT.json',{'schema':'repo_audit.saturated_clock_risk.saved_case_projection.v1','cases':summaries,
                                 'fractions_are_original_or_four_arithmetic_relations':True,
                                 'floating_fields_are_display_only':True,'new_solver_primitive_calls':0})
    put('QP_ORIGINAL_RETURN_REVIEW.json',{'saved_QP_returns':qp_rows,'count':len(qp_rows),'new_optimizations':0})
    put('RISK_INTERVAL_ORIGINALS.json',{'saved_risk_returns':interval_calls,'count':len(interval_calls),
                                      'interval_relations_verified_using_original_exp_endpoints':True,
                                      'exp_tanh_sqrt_risk_evaluations':0})
    review={'schema':'repo_audit.saturated_clock_risk.actual_saved_peer.v1','passed':True,
            'normal_job':JOB,'normal_key':KEY,'normal_complete_durable_stream_bytes':[1368,0],
            'receipt':RECEIPT_PIN,'archive':ARCHIVE_PIN,'archive_members':26,
            'source_manifest_sha256':MF_SHA,'entry_sha256':ENTRY_SHA,
            'source_peer_handoff':{'path':str(PEER/'HANDOFF.json'),**pin(read(PEER/'HANDOFF.json'))},
            'actual_original_counts':observed,'six_original_cases':summaries,
            'actual_original_usage':result['usage'],'actual_total_wall_hex':receipt['wall_seconds_hex'],
            'independent_saved_relation_check_count':len(CHECKS),'checks':CHECKS,'read_list':READS,
            'reader_elapsed_seconds':time.monotonic()-begun,
            'not_new_experiment':True,'candidate_imports':0,'QP_exp_tanh_sqrt_risk_calls':0,
            'H_Git_models_native_target_calls':0,
            'claims':['Six fixed local rate/risk cases, not natural task performance',
                      '133 original QP calls are saved actuals; independent KKT checks are not new optimizer calls',
                      '452 original exp intervals are bound to complete records, not independently reevaluated here',
                      'R06 unresolved belongs to its preproved coarse bracket only',
                      'Source mathematics review proves interval mechanism; actual reader checks saved graph/relations',
                      'Final acceptance requires original normal, receipt, complete archive, source and all typed records']}
    rp=put('ACTUAL_REVIEW.json',review)
    print(json.dumps({'passed':True,'checks':len(CHECKS),'result':rp,'scientific_calls':0},sort_keys=True))


if __name__=='__main__':
    try:
        main()
    except BaseException as error:
        put('AUDIT_FAILURE.json',{'type':type(error).__name__,'message':str(error),'traceback':traceback.format_exc(),
                                 'checks':CHECKS,'read_list':READS,'science_replayed':False})
        raise
