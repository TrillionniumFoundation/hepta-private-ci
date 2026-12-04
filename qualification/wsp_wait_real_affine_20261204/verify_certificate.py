#!/usr/bin/env python3
"""Independent exact certificate checker; no solver or producer imports."""
from fractions import Fraction as R
from pathlib import Path, PurePosixPath
import argparse, copy, hashlib, io, json, math, struct, tarfile

ARCHIVE_SHA='c05c7610f2a31e0a095d86c66ec5b69250aa78bb3aec58524dff4a0fff47cf32'
CASES=('trained_b','compiled_b')

def demand(condition,message):
    if not condition: raise ValueError(message)

def digest(data): return hashlib.sha256(data).hexdigest()

def decode(value,n):
    data=bytes.fromhex(value)
    demand(len(data)==8*n,'native word length')
    floats=struct.unpack('<'+'d'*n,data)
    demand(all(math.isfinite(v) for v in floats),'native nonfinite')
    return [R(v) for v in floats]

def frozen_archive(path):
    raw=path.read_bytes()
    demand(digest(raw)==ARCHIVE_SHA and len(raw)==672711,'frozen archive mismatch')
    answer={}
    with tarfile.open(fileobj=io.BytesIO(raw),mode='r:gz') as stream:
        for member in stream:
            part=PurePosixPath(member.name)
            demand(member.isfile() and not part.is_absolute() and '..' not in part.parts,'archive path')
            demand(member.name not in answer and member.size<=10_000_000,'archive duplicate/size')
            answer[member.name]=stream.extractfile(member).read()
    listing=json.loads(answer['MEMBERS.json'])['files']
    demand(set(answer)==set(listing)|{'MEMBERS.json'},'member set')
    for name,pin in listing.items():
        demand(len(answer[name])==pin['bytes'] and digest(answer[name])==pin['sha256'],'member byte identity')
    return answer

def independent_rows(bundle,which):
    inputs=json.loads(bundle['PROOF_INPUTS.json'])
    name='recovery/'+which+'_worker/EXACT_VERIFICATION.json'
    old=json.loads(bundle[name])
    demand(old['case']==which and len(old['witness_rows'])==50,'old case size')
    records=[]
    for support in old['witness_rows']:
        ctx=support['semantic_context']; goal=ctx['target']
        index=ctx['hidden_id']; row=inputs['hidden_subset'][str(index)]
        obs=row['native_cases'][which]
        demand(goal['hidden_id']==index and ctx['hidden_hex']==row['hidden_hex'],'native hidden identity')
        h=decode(row['hidden_hex'],49)
        demand(h[48]==1 and all(abs(v)<=1 for v in h),'hidden affine bias/range')
        ckey='baseline_checkpoint' if which=='trained_b' else 'compiled_b_checkpoint'
        demand(obs['candidate_sha256']==inputs[ckey]['sha256'],'frozen checkpoint identity')
        numbers=decode(obs['scores_hex'],6); legal=obs['legal']
        demand(len(legal)==6 and legal[1] and all(legal[t] for t in (0,4,5)),'legal terminal/WAIT')
        best=max((0,4,5),key=lambda a:(numbers[a],-a))
        threshold=numbers[best]
        demand(goal['terminal']==best and R(goal['terminal_score'])==threshold,'frozen terminal score')
        intervals={int(key):(R(val['lo']),R(val['hi'])) for key,val in goal['oracle_q'].items()}
        demand(set(intervals)=={best}|{a for a in (1,2,3) if legal[a]},'restricted oracle legal set')
        demand(all(lo<=hi for lo,hi in intervals.values()),'oracle order')
        target=goal['target']
        demand(target in (best,1),'nonterminal/WAIT target outside scope')
        separation=intervals[target][0]-max(hi for a,(lo,hi) in intervals.items() if a!=target)
        demand(separation>=R(goal['unique_gap_lower'])>R(1,1048576),'epsilon target not necessary')
        direction=1 if target==best else -1
        coefficients=[direction*v for v in h]
        demand({int(k):R(v) for k,v in support['coefficients'].items()}==
               {j:v for j,v in enumerate(coefficients) if v},'old support coefficient semantics')
        records.append({'row_id':support['row'],'hidden_id':index,'domain':row['domain'],'ordinal':row['ordinal'],
                        'state':row['state'],'target':target,'terminal':best,'hidden_hex':row['hidden_hex'],
                        'terminal_score_fraction':str(threshold),'unique_gap_lower':str(separation),
                        'a':[str(v) for v in coefficients],'b':str(direction*threshold)})
    demand(len({r['row_id'] for r in records})==50,'duplicate support')
    pins={'archive_sha256':ARCHIVE_SHA,'proof_inputs_sha256':digest(bundle['PROOF_INPUTS.json']),
          'original_certificate_sha256':digest(bundle[name]),
          'real_rows_sha256':digest(json.dumps(records,sort_keys=True,separators=(',',':')).encode())}
    return records,pins

def verify_one(certificate,records,pins,which):
    demand(certificate['case']==which and certificate['pins']==pins,'case/provenance binding')
    demand(certificate['row_ids']==[r['row_id'] for r in records],'support row binding')
    demand(certificate['all_real_weights_allowed'] is True and certificate['native_f64_unbounded_claimed'] is False,'scope changed')
    weights=[R(s) for s in certificate['weights']]
    demand(len(weights)==50 and all(v>=0 for v in weights) and sum(weights)==1,'multipliers')
    A=[[R(v) for v in row['a']] for row in records];b=[R(row['b']) for row in records]
    residual=[sum(weights[i]*A[i][j] for i in range(50)) for j in range(49)]
    demand(residual==[R(0)]*49,'nonzero exact null residual')
    kappa=-sum(weights[i]*b[i] for i in range(50))
    demand(kappa==R(certificate['kappa']) and kappa>0,'positive exact contradiction missing')
    terminal_mass=sum(weights[i] for i,row in enumerate(records) if row['target']!=1)
    wait_mass=sum(weights[i] for i,row in enumerate(records) if row['target']==1)
    demand(terminal_mass==wait_mass==R(1,2),'bias implied half masses')
    return {'status':'PASS_IDEAL_REAL_AFFINE_OBSTRUCTION','kappa':str(kappa),'kappa_display':float(kappa),
            'exact_zero_coordinates':49,'nonnegative_multipliers':50,
            'strictly_positive_multipliers':sum(v>0 for v in weights),
            'terminal_mass':str(terminal_mass),'wait_mass':str(wait_mass),
            'terminal_target_rows':sum(row['target']!=1 for row in records),
            'wait_target_rows':sum(row['target']==1 for row in records)}

def corruption_checks(proof,rows,pins,case):
    def negative(p): p['weights'][0]='-1'
    def residual(p):
        first=0
        second=next(i for i in range(1,50) if rows[i]['a']!=rows[first]['a'])
        step=min(R(p['weights'][second])/2,R(1,2**80))
        demand(step>0,'no positive corruption step')
        p['weights'][first]=str(R(p['weights'][first])+step)
        p['weights'][second]=str(R(p['weights'][second])-step)
    def kappa(p): p['kappa']='0'
    def support(p): p['row_ids'][0]=-1
    results=[]
    for name,mutate in [('negative_multiplier',negative),('nonzero_exact_residual',residual),
                        ('forged_kappa',kappa),('rebound_support',support)]:
        bad=copy.deepcopy(proof);mutate(bad)
        try: verify_one(bad,rows,pins,case)
        except ValueError: results.append(name)
        else: raise ValueError('corruption accepted: '+name)
    return results

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--archive',type=Path,required=True)
    parser.add_argument('--root',type=Path,default=Path(__file__).resolve().parent)
    parser.add_argument('--self-test',action='store_true')
    args=parser.parse_args()
    seal_raw=(args.root/'SEAL.json').read_bytes();seal=json.loads(seal_raw)
    for name,pin in seal['sources'].items():
        raw=(args.root/name).read_bytes()
        demand(len(raw)==pin['bytes'] and digest(raw)==pin['sha256'],'sealed source byte identity')
    archive=frozen_archive(args.archive)
    for name,pin in seal['archive_members'].items():
        demand(len(archive[name])==pin['bytes'] and digest(archive[name])==pin['sha256'],'sealed member identity')
    raw=(args.root/'PROOF.json').read_bytes(); proof=json.loads(raw)
    demand(proof['schema']=='hepta-fixed-wait-real-affine-certificate-v1' and proof['seal_sha256']==digest(seal_raw),'proof seal')
    demand(set(proof['cases'])<=set(CASES),'unexpected case')
    out={'schema':'hepta-real-affine-independent-check-v1','proof_sha256':digest(raw),'seal_sha256':digest(seal_raw),
         'cases':{},'new_model_calls':0,'linear_solves':0,'optimizer_calls':0,
         'conditional_on_prior_native_and_oracle_provenance':True,
         'native_f64_unbounded_impossibility_claimed':False,'root_return_impossibility_claimed':False}
    for case in CASES:
        if case not in proof['cases']:
            out['cases'][case]={'status':'NO_CERTIFICATE'};continue
        rows,pins=independent_rows(archive,case)
        out['cases'][case]=verify_one(proof['cases'][case],rows,pins,case)
        if args.self_test:
            out['cases'][case]['rejected_corruptions']=corruption_checks(proof['cases'][case],rows,pins,case)
    print(json.dumps(out,sort_keys=True,indent=2))

if __name__=='__main__':main()
