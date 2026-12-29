"""Stdlib-only original-byte audit; no candidate import or re-evaluation."""
from collections import Counter
from dataclasses import dataclass
from fractions import Fraction as F
import hashlib, json, os, sys, zipfile, zlib
from pathlib import Path, PurePosixPath
BASE=Path('/workspace/scratch/29c21622cfa1/ndu_full_ndu_pullback_v1')
OUT=Path(__file__).resolve().parent
ZIP_SHA='634431c9a4a5bd48213db6bdae48a8cdee2e835ecc552d41fae798283867aa31'
MF_SHA='9418cd0e759feff6ca87ee32eacedd28d0c78715d483e46ea8076376e3f3e113'
if hasattr(sys,'set_int_max_str_digits'): sys.set_int_max_str_digits(12000)
checks=[]; typed_counts=Counter()
def check(name,ok):
    checks.append({'name':name,'passed':bool(ok)})
    if not ok: raise AssertionError(name)
def pairs(items):
    out={}
    for k,v in items:
        if k in out: raise ValueError('Duplicate JSON key')
        out[k]=v
    return out
def loads(raw):
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))
def sha(raw): return hashlib.sha256(raw).hexdigest()
@dataclass(frozen=True)
class I:
    lo:F
    hi:F
def decode(v,depth=0):
    if depth>128: raise ValueError('Saved graph depth bound')
    typed_counts['visited']+=1
    if type(v) is dict:
        keys=set(v)
        if keys=={'fraction'} and type(v['fraction']) is list:
            n,d=v['fraction']
            if type(n) is not str or type(d) is not str or max(len(n),len(d))>10000: raise ValueError('Fraction layout')
            n,d=int(n),int(d)
            if d<=0 or max(abs(n).bit_length(),d.bit_length())>32768: raise ValueError('Fraction bound')
            q=F(n,d)
            if (q.numerator,q.denominator)!=(n,d): raise ValueError('Noncanonical Fraction')
            typed_counts['fractions']+=1
            return q
        if keys=={'interval'} and type(v['interval']) is list:
            a=v['interval']
            if type(a) is not list or len(a)!=2: raise ValueError('Interval layout')
            lo,hi=(decode(x,depth+1) for x in a)
            if type(lo) is not F or type(hi) is not F or lo>hi: raise ValueError('Interval endpoints')
            typed_counts['intervals']+=1
            return I(lo,hi)
        for tag,typ in [('tuple',tuple),('list',list)]:
            if keys=={tag} and type(v[tag]) is list:
                typed_counts[tag]+=1
                return typ(decode(x,depth+1) for x in v[tag])
        if keys=={'rejected_float_hex'}:
            if type(v['rejected_float_hex']) is not str: raise ValueError('Rejected float layout')
            typed_counts['rejected_float_descriptors']+=1
            return dict(v)
        typed_counts['maps']+=1
        return {k:decode(x,depth+1) for k,x in v.items()}
    if v is None or type(v) in (str,int,bool): return v
    raise TypeError('Unknown untagged value')
def box(x): return x if type(x) is I else I(F(x),F(x))
def add(*xs):
    xs=[box(x) for x in xs]
    return I(sum((x.lo for x in xs),F()),sum((x.hi for x in xs),F()))
def scale(a,x):
    x=box(x); return I(min(a*x.lo,a*x.hi),max(a*x.lo,a*x.hi))
def mul(a,b):
    a,b=box(a),box(b); c=[x*y for x in (a.lo,a.hi) for y in (b.lo,b.hi)]
    return I(min(c),max(c))
def overlap(a,b):
    a,b=box(a),box(b); return max(a.lo,b.lo)<=min(a.hi,b.hi)
def contains(a,b):
    a,b=box(a),box(b); return a.lo<=b.lo<=b.hi<=a.hi
def project(v):
    if type(v) is F: return {'fraction':[str(v.numerator),str(v.denominator)]}
    if type(v) is I: return {'interval':[project(v.lo),project(v.hi)],'approx_midpoint_for_reading_only':float((v.lo+v.hi)/2),'approx_width_for_reading_only':float(v.hi-v.lo)}
    if type(v) is dict: return {k:project(x) for k,x in v.items()}
    if type(v) in (tuple,list): return [project(x) for x in v]
    return v
def write(name,v):
    raw=(json.dumps(project(v),sort_keys=True,indent=2,allow_nan=False)+'\n').encode(); p=OUT/name
    with p.open('xb') as f: f.write(raw); f.flush(); os.fsync(f.fileno())
    if p.read_bytes()!=raw: raise IOError('Audit readback')
    return {'path':str(p),'bytes':len(raw),'sha256':sha(raw)}
def main():
    rawzip=(BASE/'ACTUAL.original.zip').read_bytes()
    check('fixed_archive_whole_identity',len(rawzip)==2955183 and sha(rawzip)==ZIP_SHA)
    mfraw=(BASE/'SOURCE_MANIFEST.json').read_bytes(); check('fixed_source_manifest_identity',sha(mfraw)==MF_SHA)
    report_members={x['name']:x for x in loads((BASE/'ARCHIVE_REPORT.json').read_bytes())['members']}
    members={}
    with zipfile.ZipFile(BASE/'ACTUAL.original.zip') as z:
        infos=z.infolist()
        check('archive_unique_2619_names',len(infos)==len({x.filename for x in infos})==2619)
        check('archive_exact_report_set',set(report_members)=={x.filename for x in infos})
        for info in infos:
            p=PurePosixPath(info.filename)
            check('safe_member:'+info.filename,not p.is_absolute() and '..' not in p.parts and not info.is_dir())
            raw=z.read(info); pin=report_members[info.filename]
            check('member_identity:'+info.filename,len(raw)==info.file_size==pin['bytes'] and sha(raw)==pin['sha256'] and zlib.crc32(raw)==info.CRC==pin['crc32'])
            members[info.filename]=raw
    check('archive_manifest_original_equal',members['SOURCE_MANIFEST.json']==mfraw)
    check('protocol_original_equal',members['PROTOCOL.json']==(BASE/'PROTOCOL.json').read_bytes())
    for pin in loads(mfraw)['members']:
        raw=members['actual_v1/SOURCE_ORIGINALS/'+pin['name']]
        check('original_source:'+pin['name'],len(raw)==pin['bytes'] and sha(raw)==pin['sha256'] and raw==(BASE/'source'/pin['name']).read_bytes())
    for p in (BASE/'actual_summary').rglob('*'):
        if p.is_file():
            name='actual_v1/'+p.relative_to(BASE/'actual_summary').as_posix()
            check('export_original:'+name,p.read_bytes()==members[name])
    result=loads(members['actual_v1/returns/RESULT.json']); status=loads(members['actual_v1/STATUS.original.json'])
    check('status_terminal_success',status['passed'] is True and status['returncode']==0 and status['error'] is None)
    check('source_before_after_exact',members['actual_v1/SOURCE_BEFORE.json']==members['actual_v1/SOURCE_AFTER.json'])
    for stream in ('stdout','stderr'):
        raw=members['actual_v1/'+stream.upper()+'.original']
        check('complete_'+stream,len(raw)==status[stream]['bytes'] and sha(raw)==status[stream]['sha256'])
    calls=loads(members['actual_v1/returns/CALLS.json']); index=loads(members['actual_v1/returns/INDEX.json'])
    by_name={x['name']:x for x in index['members']}; records={}; labels=Counter()
    check('retained_index_unique',len(by_name)==len(index['members']))
    for name,pin in by_name.items():
        raw=members['actual_v1/returns/'+name]
        check('retained_index:'+name,len(raw)==pin['bytes'] and sha(raw)==pin['sha256'])
        if name.startswith('record_'):
            rec=loads(raw); rec['value']=decode(rec['value']); records[name]=rec; labels[rec['label']]+=1
    check('label_counts_exact',dict(labels)==loads(members['actual_v1/returns/LABEL_COUNTS.json']))
    check('sequential_named_ids',[c['id'] for c in calls]==list(range(1,90)))
    by_case=Counter(c['case'] for c in calls)
    check('actual_named_case_counts',dict(by_case)==result['by_case']==loads(members['PROTOCOL.json'])['expected_main_by_case'])
    for c in calls:
        check('attempted:'+str(c['id']),c['attempted'] is True)
        for key,ending in [('request','.request'),('return','.return'),('failure','.failure')]:
            if key in c:
                pin=c[key]; check('call_pin:'+str(c['id'])+':'+key,pin==by_name[pin['name']]); rec=records[pin['name']]
                check('call_label:'+str(c['id'])+':'+key,rec['case']==c['case'] and rec['label']=='named.'+c['role']+ending)
        if c['returned']: check('returned_retained:'+str(c['id']),c['retained'] is True and c['expected_rejection'] is None)
        else: check('expected_failure_retained:'+str(c['id']),c['retained'] is False and c['expected_rejection_retained'] is True and c['primary_exception']['type']==c['expected_rejection'] and c['primary_exception']['operator_returned_before_error'] is False)
    check('actual_89_80_9',len(calls)==result['named_requests']==89 and sum(c['returned'] for c in calls)==result['named_returns']==result['named_retained_returns']==80 and sum(c.get('expected_rejection_retained',False) for c in calls)==result['expected_rejections']==9)
    saved_checks=[(name,rec) for name,rec in records.items() if rec['label'].startswith('check.')]
    check('all_133_saved_check_booleans',len(saved_checks)==result['checks']==133 and all(rec['value']['passed'] is True for _,rec in saved_checks))
    inner=Counter(); suffixes={'C0.forward_return':'C0_forward_returns','C0.pullback_return':'C0_pullback_returns','CE.forward_return':'CE_forward_returns','CE.pullback_return':'CE_pullback_returns','control.logsoftmax_pullback_return':'control_pullback_returns','graph.complete_forward_return':'graph_forward_returns','graph.complete_pullback_return':'graph_pullback_returns'}
    for rec in records.values():
        label=rec['label']
        if not label.startswith('inner.'): continue
        label=label[6:]
        if label.endswith('.complete_api_return'): inner['C0_point_returns']+=1
        for suffix,key in suffixes.items():
            if label==suffix or label.endswith('.'+suffix): inner[key]+=1
        if label.endswith('.lower_inverse.return') or label.endswith('.upper_inverse.return'):
            inner['inverse_bisections']+=rec['value']['bisection_steps']; inner['inverse_polynomial_evaluations']+=rec['value']['polynomial_evaluations']
    check('inner_counts_from_original_records',dict(inner)==result['inner_counts'])
    fds=[]
    for name,rec in saved_checks:
        d=rec['value']['data']
        if type(d) is not dict or 'FD' not in d: continue
        h=d['step']; observed=d['FD']; analytic=d['analytic']; exact=scale(1/(2*h),add(d['high'],scale(-1,d['low'])))
        gap=max(F(),observed.lo-analytic.hi,analytic.lo-observed.hi)
        check('saved_FD_endpoint_enclosure:'+name,contains(observed,exact))
        check('saved_FD_distance:'+name,gap==d['interval_distance']<=d['limit']==F(1,262144))
        fds.append({'record':by_name[name],'case':rec['case'],'label':rec['label'],'step':h,'analytic':analytic,'saved_fd':observed,'exact_interval_distance':gap,'conservative_endpoint_difference_upper':max(abs(observed.lo-analytic.hi),abs(observed.hi-analytic.lo))})
    check('22_saved_FD_comparisons',len(fds)==22)
    def request(i): return records[calls[i-1]['request']['name']]['value']
    def returned(i): return records[calls[i-1]['return']['name']]['value']
    summaries={}
    for alpha,fi,ri in [(4,61,62),(8,64,65)]:
        tape,pb=returned(fi),returned(ri); check('P06_reverse_actual_tape:'+str(alpha),request(ri)['graph']==tape)
        local=tape['nodes']['coupled']['tape']; prior=local['control']['probabilities']; tilted=local['ce']['posterior']['probabilities']; g=[pb['input_bars']['q'+str(i)] for i in range(2)]
        ref=[add(scale(F(alpha,4),p),scale(1-F(alpha,4),a)) for p,a in zip(prior,tilted)]
        check('P06_saved_two_path_formula:'+str(alpha),all(overlap(a,b) for a,b in zip(g,ref)))
        check('P06_translation_derivative_sum:'+str(alpha),contains(add(*g),F(1)))
        if alpha==4: check('P06_equal_temperature_prior',all(overlap(a,b) for a,b in zip(g,prior)))
        else: check('P06_actual_negative_partial',g[0].hi<0 and g[1].lo>1 and -g[0].hi+g[1].lo>1)
        summaries['P06_alpha'+str(alpha)]={'forward':calls[fi-1]['return'],'pullback':calls[ri-1]['return'],'prior':prior,'tilted':tilted,'q0_bar':g[0],'q1_bar':g[1],'local_linf_norm_lower':-g[0].hi+g[1].lo if alpha==8 else F(1)}
    tape,pb=returned(71),returned(72); check('P07_reverse_actual_tape',request(72)['graph']==tape)
    check('P07_27_distinct_reverse_nodes',pb['one_reverse_per_actual_node']==len(tape['order'])==len(set(tape['order']))==27)
    shared=add(pb['node_bars']['row0.shared'],pb['node_bars']['row1.shared'],pb['local_returns']['row1.value']['control_logits'][1])
    check('P07_shared_leaf_two_values_and_control',overlap(shared,pb['input_bars']['leaf.shared.value']))
    context=tape['nodes']['context']['tape']['ce']['posterior']['probabilities']
    root_fee=scale(-1,add(*(mul(context[i],tape['nodes']['row'+str(i)+'.value']['tape']['ce']['posterior']['probabilities'][1]) for i in range(2))))
    check('P07_root_fee_outside_inverse',overlap(root_fee,pb['input_bars']['root']))
    terminal_fee=scale(-1,add(*(pb['node_bars']['row%d.%s.net'%(i,label)] for i in range(2) for label in ('low','shared','high'))))
    check('P07_terminal_fee_all_paths',overlap(terminal_fee,pb['input_bars']['e']))
    summaries['P07']={'forward':calls[70]['return'],'pullback':calls[71]['return'],'shared_value_bar':pb['input_bars']['leaf.shared.value'],'direct_shared_value_path':add(pb['node_bars']['row0.shared'],pb['node_bars']['row1.shared']),'shared_logit_path':pb['local_returns']['row1.value']['control_logits'][1],'root_fee_bar':pb['input_bars']['root'],'terminal_fee_bar':pb['input_bars']['e'],'distinct_graph_nodes':27,'input_bars':pb['input_bars']}
    for case,ids,key,aid in [('P06',(66,67,68,69),'q0',65),('P07',(73,74,75,76),'leaf.shared.value',72)]:
        base=request(64 if case=='P06' else 71)
        for k,h in enumerate((F(1,4096),F(1,8192))):
            li,hi=ids[2*k:2*k+2]
            for sign,i in [(-1,li),(1,hi)]:
                exp_inputs=dict(base['inputs']); exp_inputs[key]+=sign*h; req=request(i)
                check('actual_fixed_perturbation:'+str(i),req['inputs']==exp_inputs and req['nodes']==base['nodes'] and req['root']==base['root'])
            f=next(x for x in fds if x['case']==case and x['step']==h); d=records[f['record']['name']]['value']['data']
            check('FD_binds_actual_primal_and_reverse:'+str(li),d['low']==returned(li)['value'] and d['high']==returned(hi)['value'] and d['analytic']==returned(aid)['input_bars'][key])
    selected=[{'record':by_name[n],'case':r['case'],'label':r['label']} for n,r in records.items() if r['case'] in ('P06','P07')]
    check('reported_scope',result['vector_or_native_or_encoder_executions']==0 and result['hard_codec_or_target_accesses']==0 and result['whole_model_gradient_qualified'] is False)
    report={'schema':'ndu.full-pullback.independent-saved-originals-review.v1','passed':True,'source_manifest_sha256':MF_SHA,'archive':{'bytes':len(rawzip),'sha256':ZIP_SHA,'members':2619},'read_scope':{'all_archive_members_sha_crc_eof':True,'all_saved_record_graphs_decoded':len(records),'all_named_calls_checked':len(calls),'selected_P06_P07_records':len(selected),'all_22_saved_FD_endpoint_arithmetic':True},'ordinary_audit_conditions':len(checks),'original_scientific_checks':133,'typed_statistics':dict(typed_counts),'named_case_counts':dict(by_case),'inner_counts_from_originals':dict(inner),'actual_result':result,'actual_status':status,'P06_P07_saved_results':summaries,'FD_records':fds,'scope':{'candidate_imports':0,'candidate_executions':0,'exp_log_C0_CE_recomputations':0,'new_FD_or_VJP':0,'native_model_vector_encoder_runs':0,'no_whole_graph_or_optimization_claim':True}}
    outputs=[write('ACTUAL_READBACK.json',report),write('CHECKS.json',checks),write('P06_P07_READ_INDEX.json',selected)]
    print(json.dumps({'passed':True,'ordinary_audit_conditions':len(checks),'outputs':outputs},sort_keys=True))
if __name__=='__main__': main()
