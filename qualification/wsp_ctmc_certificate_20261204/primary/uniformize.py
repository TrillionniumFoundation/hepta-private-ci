"""Exact integer outward uniformization of the pinned 33-state CTMC."""
from fractions import Fraction as F
import gzip
import hashlib
import json
import os
from pathlib import Path
import sys
import time

BITS=512
S=1<<BITS
TARGET=1<<(BITS-100)


def ceil_div(a,b):
    assert a>=0 and b>0
    return (a+b-1)//b


def quantize(x):
    assert x>=0
    a=x.numerator*S
    return a//x.denominator,ceil_div(a,x.denominator)


def product(a,b):
    return a[0]*b[0]//S,ceil_div(a[1]*b[1],S)


def exp_negative(x):
    assert 0<=x<=256
    if x==0:return S,S
    z=x;reductions=0
    while z>F(1,2):z/=2;reductions+=1
    total=F(1);term=F(1)
    for k in range(1,161):term=term*z/k;total+=term
    omitted=term*z/161
    tail=omitted/(1-z/162)
    lower=quantize(1/(total+tail))[0]
    upper=quantize(1/total)[1]
    result=(lower,upper)
    for _ in range(reductions):result=product(result,result)
    return result


def matrix_step(lower,upper,columns):
    n=len(columns);lo=[];hi=[]
    for i in range(n):
        a=lower[i];b=upper[i]
        lr=[];hr=[]
        for column in columns:
            v=sum(a[k]*l for k,l,h in column)
            w=sum(b[k]*h for k,l,h in column)
            lr.append(v//S);hr.append(ceil_div(w,S))
        lo.append(lr);hi.append(hr)
    return lo,hi


def compute(generator,durations,end):
    n=len(generator)
    assert n>0 and all(len(row)==n for row in generator)
    assert all(generator[i][j]>=0 for i in range(n) for j in range(n) if i!=j)
    exits=[sum(row[j] for j in range(n) if j!=i) for i,row in enumerate(generator)]
    rate=1
    while rate<max(exits):rate*=2
    p=[[F(0) for _ in range(n)] for _ in range(n)]
    for i in range(n):
        for j in range(n):p[i][j]=(1-exits[i]/rate) if i==j else generator[i][j]/rate
        assert min(p[i])>=0 and sum(p[i])==1
    columns=[]
    for j in range(n):
        column=[]
        for i in range(n):
            lo,hi=quantize(p[i][j])
            if hi:column.append((i,lo,hi))
        columns.append(column)
    lower=[[S if i==j else 0 for j in range(n)] for i in range(n)]
    upper=[row[:] for row in lower]
    work=[]
    for dt in durations:
        x=rate*dt
        assert 0<x<=256
        work.append({'dt':dt,'x':x,'weight':exp_negative(x),
                     'lo':[[0]*n for _ in range(n)],'hi':[[0]*n for _ in range(n)],'done':False})
    for k in range(1024):
        assert time.monotonic()<end,'uniformization certificate deadline'
        for item in work:
            if item['done']:continue
            wl,wh=item['weight']
            for i in range(n):
                for j in range(n):
                    item['lo'][i][j]+=wl*lower[i][j]//S
                    item['hi'][i][j]+=ceil_div(wh*upper[i][j],S)
            x=item['x'];a=x.numerator;b=x.denominator
            following=(wl*a//(b*(k+1)),ceil_div(wh*a,b*(k+1)))
            item['weight']=following
            if b*(k+2)>a:
                tail=ceil_div(following[1]*b*(k+2),b*(k+2)-a)
                if tail<=TARGET:
                    item['done']=True;item['tail']=tail;item['last_power']=k
                    for row in item['hi']:
                        for j in range(n):row[j]+=tail
        if all(v['done'] for v in work):break
        lower,upper=matrix_step(lower,upper,columns)
    assert all(v['done'] for v in work),'uniformization power budget'
    return rate,work


def controls():
    passed=[]
    for a,b in [(F(1,3),F(2,7)),(F(0),F(1)),(F(17,19),F(23,29))]:
        lo,hi=product(quantize(a),quantize(b));assert F(lo,S)<=a*b<=F(hi,S)
        passed.append('directed_scalar_product')
    assert exp_negative(F(0))==(S,S);passed.append('zero_exponential')
    rate,work=compute([[F(0),F(0)],[F(0),F(0)]],[F(1,4)],time.monotonic()+10)
    for i in range(2):
        for j in range(2):assert work[0]['lo'][i][j]<=S*(i==j)<=work[0]['hi'][i][j]
    passed.append('zero_generator_identity')
    rate,work=compute([[F(-1),F(1)],[F(1),F(-1)]],[F(1,2)],time.monotonic()+10)
    el,eh=exp_negative(F(1));v=work[0]
    assert v['lo'][0][0]<=(S+el)//2 and v['hi'][0][0]>=ceil_div(S+eh,2)
    assert v['lo'][0][1]<=(S-eh)//2 and v['hi'][0][1]>=ceil_div(S-el,2)
    passed.append('symmetric_two_state_closed_form')
    try:compute([[F(1),F(-1)],[F(0),F(0)]],[F(1,4)],time.monotonic()+10)
    except AssertionError:passed.append('negative_offdiagonal_refused')
    else:raise AssertionError('negative offdiagonal admitted')
    return passed


def main():
    root=Path(sys.argv[1]);raw_plan=(root/'UNIFORMIZATION_PLAN.json').read_bytes()
    assert hashlib.sha256(raw_plan).hexdigest()==sys.argv[2]
    plan=json.loads(raw_plan)
    for name,pin in plan['sources'].items():assert hashlib.sha256((root/name).read_bytes()).hexdigest()==pin
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    output=root/'uniformization_output';output.mkdir()
    start=time.monotonic();report={'schema':'hepta.fit53-outward-uniformization.v1','status':'running','plan_sha256':sys.argv[2]}
    try:
        checked=controls();(output/'CONTROLS.json').write_text(json.dumps({'passed':True,'checks':checked})+'\n')
        pin=plan['checkpoint'];p=Path(pin['path']);raw=p.read_bytes()
        assert len(raw)==pin['bytes'] and hashlib.sha256(raw).hexdigest()==pin['sha256']
        core=json.loads(raw)['core'];assert len(core['generators'])==3 and len(core['tables'])==12
        table_results=[];certificates=[]
        for drive in ('-1','0','1'):
            generator=[[F.from_float(x) for x in row] for row in core['generators'][drive]]
            assert len(generator)==33 and all(len(row)==33 for row in generator)
            tables=[t for t in core['tables'] if str(t['drive'])==drive]
            assert len(tables)==4
            durations=[F.from_float(t['dt']) for t in tables]
            rate,values=compute(generator,durations,start+120)
            row_defect=max(abs(sum(row)) for row in generator)
            for table,item in zip(tables,values):
                stored=[[F.from_float(x) for x in row] for row in table['matrix']]
                assert len(stored)==33 and all(len(row)==33 and min(row)>=0 for row in stored)
                errors=[[max(abs(x-F(item['lo'][i][j],S)),abs(x-F(item['hi'][i][j],S)))
                         for j,x in enumerate(row)] for i,row in enumerate(stored)]
                max_entry=max(max(row) for row in errors);row_l1=max(sum(row) for row in errors)
                residual=max(abs(sum(row)-1) for row in stored)
                x=item['dt']*row_defect;assert 0<=x<1
                drift=x/(1-x)
                normalized=row_l1+residual
                row={'drive':drive,'dt':str(item['dt']),'lambda':rate,'last_power':item['last_power'],
                     'poisson_tail_upper':str(F(item['tail'],S)),
                     'corrected_generator_entry_error_upper':str(max_entry),
                     'corrected_generator_row_l1_error_upper':str(row_l1),
                     'literal_generator_drift_bound':str(drift),
                     'literal_generator_entry_error_upper':str(max_entry+drift),
                     'literal_generator_row_l1_error_upper':str(row_l1+drift),
                     'normalized_stored_kernel_row_l1_error_upper':str(normalized),
                     'entry_display':float(max_entry+drift),'row_l1_display':float(row_l1+drift),
                     'normalized_display':float(normalized),
                     'qualified':max_entry+drift<=F(1,10**10) and row_l1+drift<=F(1,10**9)}
                table_results.append(row)
                certificates.append({'drive':drive,'dt':str(item['dt']),
                    'lower_hex':[[format(x,'x') for x in row] for row in item['lo']],
                    'upper_hex':[[format(x,'x') for x in row] for row in item['hi']]})
            print(json.dumps({'drive':drive,'powers':max(v['last_power'] for v in values),
                              'elapsed':time.monotonic()-start}),flush=True)
        epsilon=max(F(x['normalized_stored_kernel_row_l1_error_upper']) for x in table_results)
        value_error=F(6,2)*epsilon*(F(2)+6*F(24,100))
        certificate=gzip.compress((json.dumps({'fractional_bits':BITS,'tables':certificates},separators=(',',':'))+'\n').encode(),mtime=0)
        (output/'INTERVALS.json.gz').write_bytes(certificate)
        assert p.read_bytes()==raw
        report.update({'status':'completed','all_tables_qualified':all(x['qualified'] for x in table_results),
            'tables':table_results,'fractional_bits':BITS,'largest_normalized_row_l1_error_upper':str(epsilon),
            'root_policy_value_transfer_error_upper':str(value_error),
            'root_policy_gain_transfer_error_upper':str(2*value_error),
            'root_gain_transfer_error_display':float(2*value_error),
            'interval_archive_sha256':hashlib.sha256(certificate).hexdigest(),'interval_archive_bytes':len(certificate),
            'model_calls':0,'gradient_updates':0,'inputs_unchanged':True,
            'physical_constructor_or_continuum_or_external_law_verified':False})
    except BaseException as error:
        import traceback
        report.update({'status':'failed','error':repr(error),'traceback':traceback.format_exc()})
    report['wall_seconds']=time.monotonic()-start
    (output/'RESULT.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
    print(json.dumps({k:v for k,v in report.items() if k not in ('tables','traceback')},sort_keys=True))
    if report['status']!='completed':raise SystemExit(2)


if __name__=='__main__':main()
