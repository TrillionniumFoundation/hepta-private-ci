"""One frozen operator audit, with no actor or model prediction calls."""
from pathlib import Path
from fractions import Fraction
import datetime
import gzip
import hashlib
import json
import os
import resource
import signal
import time
import interval_core as core

HERE = Path(__file__).resolve().parent

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def record(path, value):
    raw = (json.dumps(value,indent=2,allow_nan=False)+'\n').encode()
    with path.open('xb') as f:
        f.write(raw);f.flush();os.fsync(f.fileno())
    return {'file':path.name,'bytes':len(raw),'sha256':digest(raw)}

def num(q):
    q=Fraction(q)
    return {'numerator':str(q.numerator),'denominator':str(q.denominator),
            'approximation_only':format(float(q),'.17g')}

def qualify():
    lo,hi,z=core.exponential_box([[0,0],[0,0]],Fraction(1,4))
    if lo!=core.identity(2) or hi!=core.identity(2):
        raise ArithmeticError('ZERO_GENERATOR_IDENTITY')
    lo,hi,meta=core.exponential_box([[-1,1],[2,-2]],Fraction(1,2))
    total=term=Fraction(1)
    even=None
    for k in range(1,82):
        term *= -Fraction(3,2)/k
        total += term
        if k==80:even=total
    elo,ehi=total,even
    rlo=[[(2+elo)/3,(1-ehi)/3],[2*(1-ehi)/3,(1+2*elo)/3]]
    rhi=[[(2+ehi)/3,(1-elo)/3],[2*(1-elo)/3,(1+2*ehi)/3]]
    for i in range(2):
        for j in range(2):
            if not Fraction(lo[i][j],core.SCALE)<=rlo[i][j]<=rhi[i][j]<=Fraction(hi[i][j],core.SCALE):
                raise ArithmeticError('ASYMMETRIC_TWO_STATE_REFERENCE')
    rejected=False
    try:
        core.exponential_box([[-1,-1],[1,-1]],Fraction(1,2))
    except ValueError as e:
        rejected=str(e)=='NON_METZLER_INPUT_NO_SILENT_CLIP'
    if not rejected:raise ArithmeticError('NEGATIVE_OFFDIAGONAL_REJECTION')
    return {'passed':True,'synthetic_helper_calls':3,'completed_synthetic_exponential_boxes':2,
            'zero':z,'asymmetric':meta,'reference':'Exact 80/81 alternating scalar Taylor polynomials and two-state closed formula; no shared uniformization reference',
            'negative_offdiagonal_rejected':True}

def compare(table,lo,hi,generator):
    lower_rows=[];upper_rows=[];widths=[];stored_rows=[];exp_lo_rows=[];exp_hi_rows=[]
    inside=0;entry_low=[];entry_high=[]
    for trow,lrow,urow in zip(table,lo,hi):
        el=[];eu=[];stored=[]
        for t,l,u in zip(trow,lrow,urow):
            t=core.exact(t);l=Fraction(l,core.SCALE);u=Fraction(u,core.SCALE)
            el.append(max(Fraction(0),l-t,t-u));eu.append(max(abs(l-t),abs(u-t)))
            widths.append(u-l);stored.append(t);inside+=int(l<=t<=u)
        entry_low.extend(el);entry_high.extend(eu)
        lower_rows.append(sum(el));upper_rows.append(sum(eu));stored_rows.append(sum(stored))
        exp_lo_rows.append(Fraction(sum(lrow),core.SCALE));exp_hi_rows.append(Fraction(sum(urow),core.SCALE))
    qrows=[sum(map(core.exact,row)) for row in generator]
    return {'max_entry_error_lower':num(max(entry_low)),'max_entry_error_upper':num(max(entry_high)),
            'max_row_L1_error_lower':num(max(lower_rows)),'max_row_L1_error_upper':num(max(upper_rows)),
            'max_interval_width':num(max(widths)),
            'stored_row_sum_min':num(min(stored_rows)),'stored_row_sum_max':num(max(stored_rows)),
            'exponential_row_sum_lower':num(min(exp_lo_rows)),'exponential_row_sum_upper':num(max(exp_hi_rows)),
            'generator_row_sum_min':num(min(qrows)),'generator_row_sum_max':num(max(qrows)),
            'saved_entries_inside_exact_exponential_box':inside,'entries':len(entry_low),
            'inside_count_is_not_a_machine_tolerance_pass_rate':True}

def main():
    resource.setrlimit(resource.RLIMIT_CPU,(59,60))
    resource.setrlimit(resource.RLIMIT_AS,(268435456,268435456))
    def deadline(signum,frame):
        raise TimeoutError('FROZEN_OPERATOR_AUDIT_DEADLINE')
    signal.signal(signal.SIGALRM,deadline)
    signal.signal(signal.SIGXCPU,deadline)
    signal.alarm(115)
    cpu,wall=time.process_time(),time.perf_counter()
    freeze_raw=(HERE/'SOURCE_FREEZE.json').read_bytes()
    freeze=json.loads(freeze_raw)
    for item in freeze['files']:
        raw=Path(item['path']).read_bytes()
        if len(raw)!=item['bytes'] or digest(raw)!=item['sha256']:
            raise ValueError('FROZEN_SOURCE_BYTES')
    record(HERE/'INTENT.json',{'request_id':'wsp25-7b12-e6-table-consistency-v1',
        'source_freeze_sha256':digest(freeze_raw),'at_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
        'maximum_original_table_exponential_evaluations':12,'new_Actor_forward_calls':0})
    output=HERE/'private_intervals'
    output.mkdir(mode=0o700,exist_ok=False)
    result={'schema':'hepta-e6-table-consistency-result-v1','complete':False,
            'source_freeze_sha256':digest(freeze_raw),'tables':[],
            'original_operator_evaluations_started':0,'original_operator_evaluations_completed':0,
            'new_Actor_gradient_DP_world_weight_write_calls':[0,0,0,0,0]}
    try:
        packed=Path(freeze['input']['path']).read_bytes()
        if digest(packed)!=freeze['input']['gzip_sha256']:
            raise ValueError('CHECKPOINT_PACKED_IDENTITY')
        raw=gzip.decompress(packed)
        if digest(raw)!=freeze['input']['raw_sha256'] or len(raw)!=640760:
            raise ValueError('CHECKPOINT_RAW_IDENTITY')
        model=json.loads(raw)
        qmap=model['core']['generators'];tables=model['core']['tables']
        if (model['family']!='renewal' or model['n_grid']!=31
                or set(qmap)!=set(('-1','0','1'))
                or any(len(q)!=33 or any(len(row)!=33 for row in q) for q in qmap.values())):
            raise ValueError('FROZEN_MODEL_SCOPE')
        expected=[(dt,drive) for dt in (0.25,0.5,0.75,1.5) for drive in (-1,0,1)]
        if [(x['dt'],x['drive']) for x in tables]!=expected:
            raise ValueError('FROZEN_TABLE_MENU')
        record(HERE/'QUALIFICATION_INTENT.json',{'synthetic_helper_calls_max':3,'model_calls':0})
        result['qualification']=qualify()
        record(HERE/'QUALIFICATION_RESULT.json',result['qualification'])
        for i,table in enumerate(tables):
            if len(table['matrix'])!=33 or any(len(row)!=33 for row in table['matrix']):
                raise ValueError('TABLE_SHAPE')
            record(output/f'{i:02d}.INTENT.json',{'index':i,'drive':table['drive'],'dt':table['dt']})
            result['original_operator_evaluations_started']+=1
            c,w=time.process_time(),time.perf_counter()
            q=qmap[str(table['drive'])]
            lo,hi,metadata=core.exponential_box(q,table['dt'])
            summary=compare(table['matrix'],lo,hi,q)
            interval=record(output/f'{i:02d}.INTERVAL.private.json',{'metadata':metadata,'lower_words':lo,'upper_words':hi})
            row={'index':i,'drive':table['drive'],'dt':table['dt'],'interval':interval,
                 'summary':summary,'metadata':metadata,'CPU_seconds':time.process_time()-c,'wall_seconds':time.perf_counter()-w}
            record(output/f'{i:02d}.RESULT.json',row)
            result['tables'].append(row)
            result['original_operator_evaluations_completed']+=1
        result['complete']=len(result['tables'])==12
    except BaseException as error:
        result['failure']={'type':type(error).__name__,'message':str(error)}
    finally:
        signal.alarm(0)
        result['CPU_seconds_before_terminal_record']=time.process_time()-cpu
        result['wall_seconds_before_terminal_record']=time.perf_counter()-wall
        result['maximum_RSS_KiB']=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        result['no_reproduction_of_original_Torch_matrix_exp']=True
        result['no_new_model_quality_claim']=True
        record(HERE/'RESULT.json',result)
    print(json.dumps({'complete':result['complete'],'operators':result['original_operator_evaluations_completed'],
                      'failure':result.get('failure'),'CPU_seconds':result['CPU_seconds_before_terminal_record']}))
    return result['complete']

if __name__=='__main__':
    raise SystemExit(0 if main() else 1)
