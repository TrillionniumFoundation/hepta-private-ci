#!/usr/bin/env python3
from fractions import Fraction as F
from pathlib import Path
import argparse, datetime, hashlib, json, math, os, resource, time
from construct_rows import CASES, construct, read_archive, require, sha

def chart_solve(rows):
    n=len(rows[0])
    require(len(rows)==n+1,'chart dimension')
    matrix=[]
    for j in range(n):
        values=[F(rows[i][j]) for i in range(n)]+[-F(rows[-1][j])]
        denominator=math.lcm(*(v.denominator for v in values))
        matrix.append([v.numerator*(denominator//v.denominator) for v in values])
    previous=1; swaps=0
    for k in range(n-1):
        pivot_row=next((r for r in range(k,n) if matrix[r][k]),None)
        if pivot_row is None: return None,{'fixed_chart':'singular','pivot':k}
        if pivot_row!=k: matrix[k],matrix[pivot_row]=matrix[pivot_row],matrix[k];swaps+=1
        pivot=matrix[k][k]
        for i in range(k+1,n):
            coefficient=matrix[i][k]
            for j in range(k+1,n+1):
                value=matrix[i][j]*pivot-coefficient*matrix[k][j]
                require(value%previous==0,'Bareiss division not exact')
                matrix[i][j]=value//previous
            matrix[i][k]=0
        previous=pivot
    if matrix[-1][-2]==0: return None,{'fixed_chart':'singular','pivot':n-1}
    solution=[F(0)]*n
    for i in range(n-1,-1,-1):
        solution[i]=(F(matrix[i][-1])-sum(F(matrix[i][j])*solution[j] for j in range(i+1,n)))/matrix[i][i]
    return solution+[F(1)],{'fixed_chart':'nonsingular','row_swaps':swaps,'dimension':n,'exact_linear_solves':1}

def check(rows,rhs,y):
    require(len(y)==len(rows) and all(v>=0 for v in y) and sum(y)==1,'nonnegative normalized weights')
    residual=[sum(y[i]*rows[i][j] for i in range(len(rows))) for j in range(len(rows[0]))]
    require(all(v==0 for v in residual),'exact residual not zero')
    kappa=-sum(v*b for v,b in zip(y,rhs))
    require(kappa>0,'no strict contradiction')
    return kappa

def controls():
    fixtures=[[[F(1),F(0)],[F(0),F(1)],[F(-1),F(-1)]],
              [[F(0),F(1)],[F(1),F(0)],[F(-1),F(-1)]]]
    for a in fixtures:
        y,meta=chart_solve(a);y=[v/sum(y) for v in y]
        require(check(a,[F(0),F(0),F(-1)],y)==F(1,3),'positive fixture')
    singular,meta=chart_solve([[F(1),F(0)],[F(2),F(0)],[F(-3),F(0)]])
    require(singular is None,'singular chart accepted')
    mixed,_=chart_solve([[F(1),F(0)],[F(0),F(1)],[F(1),F(1)]])
    require(any(v<0 for v in mixed),'mixed-sign fixture')
    return ['strict_contradiction','row_pivot_swap','singular_fixed_chart','mixed_sign_null_vector']

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--archive',type=Path)
    parser.add_argument('--self-test-only',action='store_true')
    args=parser.parse_args(); root=Path(__file__).resolve().parent
    if args.self_test_only:
        print(json.dumps({'controls':controls(),'real_data_solves':0}));return
    require(args.archive is not None,'archive argument required')
    seal_bytes=(root/'SEAL.json').read_bytes();seal=json.loads(seal_bytes)
    for name,pin in seal['sources'].items():
        raw=(root/name).read_bytes()
        require(len(raw)==pin['bytes'] and sha(raw)==pin['sha256'],'sealed source changed')
    require(not (root/'RESULT.json').exists() and not (root/'PROOF.json').exists(),'refuse overwrite')
    resource.setrlimit(resource.RLIMIT_CPU,(120,120))
    resource.setrlimit(resource.RLIMIT_AS,(1024**3,1024**3))
    started=time.monotonic();cpu=time.process_time()
    files=read_archive(args.archive)
    proofs={};results={}
    for case in CASES:
        one=time.monotonic()
        derived,pins=construct(files,case)
        a=[[F(v) for v in row['a']] for row in derived]; b=[F(row['b']) for row in derived]
        y,meta=chart_solve(a)
        entry={'rows':50,'dimensions':49,'pins':pins,'row_ids':[row['row_id'] for row in derived],
               'linear_solve':meta,'scope':'fixed native hidden words and fixed terminal table; ideal real affine WAIT head'}
        if y is None:
            entry['status']='INCONCLUSIVE_SINGULAR_FIXED_CHART'
        elif any(v<0 for v in y) or sum(y)<=0:
            entry['status']='INCONCLUSIVE_NOT_NONNEGATIVE';entry['negative_multipliers']=sum(v<0 for v in y)
        else:
            y=[v/sum(y) for v in y]
            residual=[sum(y[i]*a[i][j] for i in range(50)) for j in range(49)]
            require(all(v==0 for v in residual),'exact solve residual')
            kappa=-sum(v*t for v,t in zip(y,b))
            if kappa<=0:
                entry['status']='INCONCLUSIVE_NO_STRICT_CONTRADICTION';entry['kappa']=str(kappa)
            else:
                require(check(a,b,y)==kappa,'algebra check')
                entry.update(status='PROVED_IDEAL_REAL_AFFINE_INFEASIBLE',kappa=str(kappa),kappa_display=float(kappa),
                             strictly_positive_multipliers=sum(v>0 for v in y),zero_residual_coordinates=49)
                proofs[case]={'case':case,'pins':pins,'row_ids':entry['row_ids'],'weights':[str(v) for v in y],
                              'kappa':str(kappa),'all_real_weights_allowed':True,'native_f64_unbounded_claimed':False}
        entry['wall_seconds']=time.monotonic()-one;results[case]=entry
    proof={'schema':'hepta-fixed-wait-real-affine-certificate-v1','seal_sha256':sha(seal_bytes),'cases':proofs}
    proof_bytes=(json.dumps(proof,sort_keys=True,indent=2)+'\n').encode()
    with (root/'PROOF.json').open('xb') as f:f.write(proof_bytes)
    output={'schema':'hepta-fixed-wait-real-affine-result-v1','seal_sha256':sha(seal_bytes),
            'finished_at_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
            'proof_sha256':sha(proof_bytes),'cases':results,'wall_seconds':time.monotonic()-started,
            'cpu_seconds':time.process_time()-cpu,'peak_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            'real_case_exact_linear_solves':2,'optimization_calls':0,'new_native_calls':0,'new_worlds':0,
            'unbounded_native_f64_claimed':False,'root_return_impossibility_claimed':False}
    with (root/'RESULT.json').open('x') as f:json.dump(output,f,sort_keys=True,indent=2);f.write('\n')
    print(json.dumps({'cases':{k:{'status':v['status'],'kappa_display':v.get('kappa_display')} for k,v in results.items()},
                      'wall_seconds':output['wall_seconds'],'cpu_seconds':output['cpu_seconds'],
                      'proof_sha256':output['proof_sha256']},indent=2))

if __name__=='__main__':main()
