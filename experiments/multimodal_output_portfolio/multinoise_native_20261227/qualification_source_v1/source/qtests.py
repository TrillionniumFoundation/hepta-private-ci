"""Interpret saved libtest output only; never re-evaluate a C0 or transcendental."""
import hashlib,re,struct
from fractions import Fraction
from qio import parse,save

DIRECT_FORWARD={'Q03':1,'Q04':3,'Q05':2,'Q06':2,'Q07':33,'Q08':33,'Q09':1,'Q11':1,'Q12':2,'Q13':2}
DIRECT_VJP={'Q03':1,'Q04':3,'Q05':2,'Q07':1,'Q08':1,'Q11':6}
def word_fraction(word):
    if type(word) is not str or re.fullmatch('[0-9a-f]{16}',word) is None:raise ValueError('Original exact F64 word')
    u=int(word,16);e=(u>>52)&2047;f=u&((1<<52)-1)
    if e==2047:raise ValueError('Nonfinite saved number')
    n=f if e==0 else (1<<52)|f;shift=-1074 if e==0 else e-1075
    if u>>63:n=-n
    return Fraction(n*(1<<shift),1) if shift>=0 else Fraction(n,1<<(-shift))
def analyse(raw,matrix,out):
    if not raw.endswith(b'\n'):raise ValueError('Complete LF-terminated original test stdout')
    text=raw.decode('utf-8');expected=[x['rust_test'] for x in matrix['groups']]
    starts=[];records=[];non_json=[]
    for number,line in enumerate(text.splitlines(),1):
        prefix=line
        if '{' in line:
            at=line.index('{');prefix=line[:at];value=parse(line[at:])
            if set(value)!={'schema','case','label','value'} or value['schema']!='ndu.multinoise.synthetic-original.v1':raise ValueError('Full typed synthetic record envelope')
            records.append({'line':number,'original_sha256':hashlib.sha256((line+'\n').encode()).hexdigest(),'record':value})
        else:non_json.append(line)
        if prefix:
            match=re.fullmatch(r'test tests::(q[0-9]{2}_[a-z0-9_]+) \.\.\. (?:ok)?',prefix)
            if match:starts.append(match.group(1))
            elif '{' in line:raise ValueError('Unexpected prefix on retained JSON original')
    save(out/'SYNTHETIC_RECORDS.json',{'records':records,'harness_non_json_lines':non_json})
    if starts!=expected or 'running 16 tests' not in non_json:raise ValueError('Exactly the frozen 16 harness tests')
    endings=[x for x in non_json if x.startswith('test result:')]
    if len(endings)!=1 or re.fullmatch(r'test result: ok\. 16 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in [0-9.]+s',endings[0]) is None:raise ValueError('Complete original libtest success summary')
    grouped={c:[] for c in ['Q%02d'%i for i in range(1,17)]}
    for item in records:
        v=item['record'];grouped[v['case']].append(v)
    if any(not xs for xs in grouped.values()):raise ValueError('Each fixed group retains originals')
    def values(case,label):return [v['value'] for v in grouped[case] if v['label']==label]
    for case in grouped:
        nf=DIRECT_FORWARD.get(case,0);nv=DIRECT_VJP.get(case,0)
        for label,want in [('forward_request',nf),('forward_return',nf),('forward_admission',nf),('vjp_request',nv),('vjp_return',nv),('vjp_admission',nv)]:
            if len(values(case,label))!=want:raise ValueError('Exact direct retained primitive count '+case+':'+label)
        if any(x for x in values(case,'forward_admission')+values(case,'vjp_admission')):raise ValueError('No silent numerical rejection')
    fd=[]
    for case in ('Q07','Q08'):
        rows=values(case,'coordinate_fd')
        if [(x['coordinate'],x['step_word']) for x in rows] != [(i,struct.pack('>d',h).hex()) for i in range(8) for h in (2.0**-18,2.0**-19)]:raise ValueError('All independent slots and two original steps')
        for row in rows:
            a=word_fraction(row['analytic_word']);b=word_fraction(row['fd_word']);bound=word_fraction(row['bound_word'])
            passed=bound>0 and abs(a-b)<=bound and abs(a)>100*bound
            fd.append({'case':case,**row,'saved_word_exact_comparison_passed':passed})
            if not passed:raise ValueError('Saved FD words violate unchanged bound/signal gate')
    protocol=[]
    for case,items in grouped.items():
        for v in items:
            if v['label']=='protocol_return':protocol.append({'case':case,'response':v['value']})
            elif v['label'] in ('stream_return','stream_rejection'):
                for line in v['value']['stdout'].splitlines():protocol.append({'case':case,'response':parse(line)})
    forwards=[x for x in protocol if x['response']['operation']=='C0_STEP']
    vjps=[x for x in protocol if x['response']['operation'] in ('C0_VJP','MAX_VJP')]
    if len(forwards)!=8 or len(vjps)!=3:raise ValueError('In-memory protocol primitive returns')
    if any(x['response']['numerical_admitted'] is not True for x in forwards+vjps):raise ValueError('In-memory numerical gate')
    if len(values('Q11','invalid_seed_return'))!=3 or len(values('Q16','rejection_return'))!=5 or len(values('Q16','stream_rejection'))!=3:raise ValueError('Original rejection matrix')
    plan={'direct_forward_returns':sum(DIRECT_FORWARD.values()),'in_memory_protocol_forward_returns':len(forwards),
        'total_test_forward_returns':88,'direct_vjp_returns':sum(DIRECT_VJP.values()),'in_memory_protocol_vjp_returns':len(vjps),
        'total_test_successful_vjp_returns':17,'invalid_seed_vjp_attempts':3,'coordinate_FD_comparisons':len(fd),
        'real_worker_process_wire_calls':0,'not_fully_retained_inner_error_values':5,
        'limitation':'Five post-failure Session.handle calls in Q16 only assert is_err; their exact error strings are not emitted by frozen V1. This report does not reconstruct them.'}
    wire={}
    for case,kind in [('Q07','component'),('Q08','radial')]:
        req=values(case,'forward_request');ret=values(case,'forward_return');bars=values(case,'vjp_return')[0]
        if len(req)!=33 or req[0]['risk_kind']!=kind:raise ValueError('Saved original base request')
        # Two issued contexts are necessary to exercise both VJP operations
        # once without reusing an already consumed primal.
        wire[kind]={'base_request':req[0],'base_return':ret[0],'base_vjp':bars,
            'source_case':case,'base_forward_ordinal':0,'inputs_newly_generated':False,
            'two_fresh_contexts_of_same_saved_input':True,'wire_max_case':'exact F64 tie, first issued context wins'}
    save(out/'SAVED_FD_CHECKS.json',{'checks':fd,'count':32,'passed':True})
    save(out/'TEST_COUNTS.json',plan);save(out/'WIRE_INPUTS_FROM_TEST_RETURNS.json',wire)
    return wire,plan
