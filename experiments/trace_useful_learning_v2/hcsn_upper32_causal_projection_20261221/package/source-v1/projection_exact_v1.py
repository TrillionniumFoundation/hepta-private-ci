"""Exact saved-data conditional floors; no native model, encoder, solver or target generation."""
from pathlib import Path
from fractions import Fraction
from collections import Counter
import argparse, array, hashlib, json, math, resource, struct, sys, time, traceback

HERE = Path(__file__).resolve().parent
EXPERIMENT = 'hepta-p15-causal-target-projection-round0-d01ae8c518bc-v1'
DOMAINS = ('S', 'C')
N, T, C = 32, 80, 4
LIMIT = 16 * 1024 * 1024
OPS, CHECKS, FAILURES = Counter(), Counter(), []
ZERO = Fraction(0)

def add(a,b):
    OPS['fraction_add'] += 1
    return a+b
def sub(a,b):
    OPS['fraction_subtract'] += 1
    return a-b
def mul(a,b):
    OPS['fraction_multiply'] += 1
    return a*b
def div(a,b):
    OPS['fraction_divide'] += 1
    return a/b
def check(ok,category,detail):
    CHECKS[category] += 1
    if not ok:
        FAILURES.append({'category':category,'detail':detail})
        raise AssertionError(category+': '+str(detail))
def equal(a,b,category,detail):
    OPS['fraction_equality'] += 1
    check(a==b,category,detail)
def positive(a):
    OPS['fraction_order_comparison'] += 1
    return a>ZERO
def rat(q):
    return [str(q.numerator),str(q.denominator)]
def display(q):
    OPS['fraction_to_display_float'] += 1
    try:
        value=float(q)
    except OverflowError:
        return None
    return value if math.isfinite(value) else None
def brief(q):
    return {'exact':rat(q),'binary64_display':display(q)}
def jb(value):
    return (json.dumps(value,ensure_ascii=False,separators=(',',':'),allow_nan=False)+'\n').encode()

class Output:
    def __init__(self,root):
        self.root,self.bytes,self.files=root,0,[]
    def reserve(self,n):
        if self.bytes+n>LIMIT-65536:
            raise RuntimeError('aggregate output cap would be exceeded')
        self.bytes+=n
    def write(self,name,body):
        if not isinstance(body,bytes):body=jb(body)
        self.reserve(len(body))
        with (self.root/name).open('xb') as f:f.write(body)
        self.files.append(name)
    def line(self,f,value):
        body=jb(value);self.reserve(len(body));f.write(body)

def binary(values,code):
    a=array.array(code,values)
    check(a.itemsize==(8 if code=='d' else 4),'array_itemsize',code)
    if sys.byteorder!='little':a.byteswap()
    return a.tobytes()

def read_inputs():
    m=json.loads((HERE/'INPUT_MANIFEST.json').read_text());blobs={}
    for e in m['files']:
        b=(HERE/e['path']).read_bytes()
        check(len(b)==e['bytes'] and hashlib.sha256(b).hexdigest()==e['sha256'],'input_pin',e['path'])
        blobs[e['path']]=b
    fit=blobs['inputs/fit_inputs.bin'];raw=blobs['inputs/COLLOCATION_ROWS.f64le']
    samples=json.loads(blobs['inputs/SAMPLES.json']);known=json.loads(blobs['inputs/KNOWN_T0_ALIAS.json'])
    check(fit[:8]==b'HCSNI01\0','fixture_header','magic')
    count,frames,repeats=struct.unpack_from('>3I',fit,8)
    check((count,frames,repeats)==(5999,8,10),'fixture_header','shape')
    check(len(fit)==20+count*8*5*4+count,'fixture_length',len(fit))
    check(len(samples)==N,'samples_length',len(samples))
    check(len(raw)==N*T*C*9*8,'collocation_length',len(raw))
    source,repeated=[],[]
    for e,sample in enumerate(samples):
        i=sample['sample']
        check(i==(37*e+17)%1000 and 0<=i<count,'original_sample_order',e)
        check(fit[20+count*160+i]==sample['label'],'label_provenance_only',e)
        b=fit[20+i*160:20+(i+1)*160]
        check(all(math.isfinite(v) for v in struct.unpack('<40f',b)),'finite_input',e)
        source.append(b);repeated.append(b''.join(b[k:k+20]*10 for k in range(0,160,20)))
        OPS['fixture_f32_fields_read']+=40
    y=[[[None]*C for _ in range(T)] for _ in range(N)]
    y2=[[[None]*C for _ in range(T)] for _ in range(N)]
    for e in range(N):
        for t in range(T):
            for c in range(C):
                value=struct.unpack_from('<d',raw,((e*T+t)*C+c)*72+64)[0]
                check(math.isfinite(value),'finite_target',[e,t,c+4])
                q=Fraction.from_float(value);OPS['target_dyadic_conversions']+=1
                y[e][t][c]=q;y2[e][t][c]=mul(q,q);OPS['original_target_squares']+=1
    return source,repeated,y,y2,known

def stats(members,t,c,y,y2):
    sy,sy2=ZERO,ZERO
    for e in members:
        sy=add(sy,y[e][t][c]);sy2=add(sy2,y2[e][t][c])
        OPS['group_sum_y_additions']+=1;OPS['group_sum_y2_additions']+=1
    n=len(members);mu=div(sy,n);sse=sub(sy2,div(mul(sy,sy),n))
    OPS['group_cell_statistics']+=1;OPS['fraction_order_comparison']+=1
    check(sse>=ZERO,'group_sse_nonnegative',[t,c+4,members])
    rs,rs2,rr=ZERO,ZERO,[]
    for e in members:
        r=sub(y[e][t][c],mu);rr.append(r);rs=add(rs,r);rs2=add(rs2,mul(r,r))
        OPS['group_residual_members_checked']+=1
    equal(rs,ZERO,'group_residual_zero',[t,c+4,members])
    equal(rs2,sse,'group_sse_direct_residual',[t,c+4,members])
    return {'sum_y':sy,'sum_y2':sy2,'mean':mu,'sse':sse,'residual_sum':rs,'residual_square_sum':rs2,'residuals':rr}

def main(output):
    started,cpu=time.perf_counter(),time.process_time()
    out=Output(output);source,repeated,y,y2,known=read_inputs()
    out.write('CONTEXT_FRAMES.f32le',b''.join(source))
    energy=[[ZERO]*C for _ in range(T)]
    for t in range(T):
        for c in range(C):
            for e in range(N):
                energy[t][c]=add(energy[t][c],y2[e][t][c]);OPS['source_energy_additions']+=1
    projection=[0.0]*(2*N*T*C);residual=[0.0]*len(projection)
    assignment=[-1]*(2*T*N)
    all_groups,floors,time_records=[],[],[]
    with (output/'GROUPS.jsonl').open('xb') as f:
        out.files.append('GROUPS.jsonl')
        for di,domain in enumerate(DOMAINS):
            domain_groups,domain_floors=[],[]
            for t in range(T):
                steps=t if domain=='S' else t+1
                mapping={}
                for e in range(N):
                    key=repeated[e][:20*steps];mapping.setdefault(key,[]).append(e)
                    OPS['prefix_key_insertions']+=1;OPS['prefix_key_bytes']+=len(key)
                    compact=source[e][:20*((steps+9)//10)]
                    rebuilt=b''.join(compact[k:k+20]*10 for k in range(0,len(compact),20))[:20*steps]
                    check(rebuilt==key,'compact_prefix_equivalence',[domain,t,e])
                    OPS['compact_verification_bytes']+=len(rebuilt)
                groups=[];floor=[ZERO]*C;projected_energy=[ZERO]*C
                check(sorted(e for members in mapping.values() for e in members)==list(range(N)),
                      'time_partition_complete',[domain,t])
                for gi,(key,members) in enumerate(mapping.items()):
                    ss=[stats(members,t,c,y,y2) for c in range(C)]
                    for e in members:
                        check(repeated[e][:20*steps]==key,'group_prefix_equal',[domain,t,gi,e])
                        assignment[(di*T+t)*N+e]=gi
                    for c in range(C):
                        floor[c]=add(floor[c],ss[c]['sse'])
                        projected_energy[c]=add(projected_energy[c],mul(len(members),mul(ss[c]['mean'],ss[c]['mean'])))
                        for ri,e in enumerate(members):
                            ix=((di*N+e)*T+t)*C+c
                            projection[ix]=display(ss[c]['mean']);residual[ix]=display(ss[c]['residuals'][ri])
                            check(projection[ix] is not None and residual[ix] is not None,'finite_display',[domain,t,c+4,e])
                    compact=source[members[0]][:20*((steps+9)//10)]
                    record={'domain':domain,'time':t,'group_id_within_time':gi,'members':members,
                            'visible_step_count':steps,'source_unique_frames_hex':compact.hex(),
                            'cells':[{'cell':c+4,**{k:rat(v) for k,v in ss[c].items() if k!='residuals'}} for c in range(C)]}
                    out.line(f,record);groups.append({'members':members,'stats':ss});OPS['saved_group_records']+=1
                for c in range(C):
                    equal(energy[t][c],add(floor[c],projected_energy[c]),'time_square_decomposition',[domain,t,c+4])
                    time_records.append({'domain':domain,'time':t,'cell':c+4,'groups':len(groups),
                                         'source_energy':rat(energy[t][c]),'floor':rat(floor[c]),
                                         'projected_energy':rat(projected_energy[c])})
                f.flush();domain_groups.append(groups);domain_floors.append(floor)
            all_groups.append(domain_groups);floors.append(domain_floors)
    refinement=[]
    for t in range(T):
        sg,cg=all_groups[0][t],all_groups[1][t];parents=[]
        for hi,h in enumerate(cg):
            pp={assignment[t*N+e] for e in h['members']}
            check(len(pp)==1,'fine_group_one_parent',[t,hi]);parent=next(iter(pp))
            check(set(h['members']).issubset(sg[parent]['members']),'fine_group_subset',[t,hi,parent])
            parents.append(parent)
        for gi,g in enumerate(sg):
            members=[e for hi,h in enumerate(cg) if parents[hi]==gi for e in h['members']]
            check(sorted(members)==sorted(g['members']),'refinement_complete',[t,gi])
        for c in range(C):
            between=ZERO
            for hi,h in enumerate(cg):
                d=sub(h['stats'][c]['mean'],sg[parents[hi]]['stats'][c]['mean'])
                between=add(between,mul(len(h['members']),mul(d,d)))
            delta=sub(floors[0][t][c],floors[1][t][c])
            equal(delta,between,'time_refinement_identity',[t,c+4]);OPS['fraction_order_comparison']+=1
            check(delta>=ZERO,'refinement_nonnegative',[t,c+4])
            refinement.append({'time':t,'cell':c+4,'groups_S':len(sg),'groups_C':len(cg),
                               'B_S':brief(floors[0][t][c]),'B_C':brief(floors[1][t][c]),
                               'reduction':brief(delta),'between_means':rat(between),'exact_identity':True})
    check(len(all_groups[0][0])==1,'known_t0_S_group_count',len(all_groups[0][0]))
    check(len(all_groups[1][0])==29,'known_t0_C_group_count',len(all_groups[1][0]))
    for c in range(C):
        v=known[str(c+4)];expected=Fraction(int(v['numerator']),int(v['denominator']))
        equal(floors[0][0][c],expected,'known_t0_saved_alias_floor',c+4)
    summaries=[]
    for c in range(C):
        totals=[]
        for di in range(2):
            total=ZERO
            for t in range(T):total=add(total,floors[di][t][c])
            totals.append(total)
        delta=sub(totals[0],totals[1])
        positive_s=[t for t in range(T) if positive(floors[0][t][c])]
        positive_c=[t for t in range(T) if positive(floors[1][t][c])]
        strict=[t for t in range(T) if positive(sub(floors[0][t][c],floors[1][t][c]))]
        summaries.append({'cell':c+4,'B_S':brief(totals[0]),'B_C':brief(totals[1]),
                          'reduction':brief(delta),'relative_reduction':brief(div(delta,totals[0])) if totals[0] else None,
                          'MSE_floor_S':brief(div(totals[0],N*T)),'MSE_floor_C':brief(div(totals[1],N*T)),
                          'positive_floor_times_S':positive_s,'positive_floor_times_C':positive_c,'strict_reduction_times':strict})
    for key,expected in [('target_dyadic_conversions',10240),('original_target_squares',10240),
                         ('prefix_key_insertions',5120),('prefix_key_bytes',4096000),
                         ('compact_verification_bytes',4096000),('group_sum_y_additions',20480),
                         ('group_sum_y2_additions',20480),('group_residual_members_checked',20480)]:
        check(OPS[key]==expected,'fixed_operation_count',[key,OPS[key],expected])
    check(CHECKS['time_square_decomposition']==640,'fixed_identity_count','640 square identities')
    check(CHECKS['time_refinement_identity']==320,'fixed_identity_count','320 refinement identities')
    check(len(refinement)==320 and len(time_records)==640,'fixed_saved_rows',[len(refinement),len(time_records)])
    out.write('ASSIGNMENT.i32le',binary(assignment,'i'))
    out.write('PROJECTION_DISPLAY.f64le',binary(projection,'d'))
    out.write('RESIDUAL_DISPLAY.f64le',binary(residual,'d'))
    out.write('TIME_DECOMPOSITION.json',time_records)
    out.write('TIME_REFINEMENT.json',refinement)
    out.write('CELL_SUMMARY.json',summaries)
    out.write('GROUP_COUNTS.json',{domain:[len(g) for g in all_groups[di]] for di,domain in enumerate(DOMAINS)})
    no_calls={'native_forwards':0,'native_law_calls':0,'vjp_jvp_calls':0,'solvers':0,
              'target_generation_calls':0,'normal_equations_recomputed':0,'equivalent_parameters_refitted':0}
    out.write('COUNTS.json',{'operations':dict(OPS),'checks_by_category':dict(CHECKS),**no_calls,
                           'integer_indexing_dictionary_and_json_io_not_counted_as_fraction_operations':True})
    out.write('CHECKS.json',{'all_passed':not FAILURES,'checks_by_category':dict(CHECKS),
                           'logical_checks_total':sum(CHECKS.values()),'failures':FAILURES})
    report={'schema':'hepta.p15.causal-projection.result.v1','experiment_id':EXPERIMENT,
            'status':'completed','scope':'exact conditional variance of fixed saved targets; no native or causal-intervention qualification',
            'samples':N,'ticks':T,'cells':[4,5,6,7],'domains':list(DOMAINS),'summaries':summaries,
            'all_fraction_identities_passed':not FAILURES,**no_calls,
            'core_wall_seconds_before_report_write':time.perf_counter()-started,
            'core_cpu_seconds_before_report_write':time.process_time()-cpu,
            'max_rss_kib_linux':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            'output_bytes_before_report':out.bytes,
            'conditional_projection_changes_argmin_in_same_legal_family':False,
            'current_message_bound_is_achieved_by_13_column_model':False,'independent_confirmation_sample':False}
    out.write('REPORT.json',report)
    manifest=[]
    for name in sorted(out.files):
        b=(output/name).read_bytes();manifest.append({'path':name,'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()})
    out.write('OUTPUT_MANIFEST.json',{'files':manifest,'manifest_self_excluded':True})
    print(json.dumps(report,ensure_ascii=False,indent=2,allow_nan=False))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',required=True);args=p.parse_args()
    output=Path(args.output).resolve()
    if not output.is_dir():raise SystemExit('launcher must create the fresh output directory')
    try:
        main(output)
    except BaseException:
        failure={'experiment_id':EXPERIMENT,'failures':FAILURES,'operations':dict(OPS),
                 'checks_by_category':dict(CHECKS),'traceback':traceback.format_exc()}
        try:
            with (output/'CORE_FAILURE.json').open('x') as f:json.dump(failure,f,indent=2);f.write('\n')
        finally:
            raise
