"""Independent standard-library check of saved affine-head infeasibility.

Rebuilds all inequalities from original binary64 features and scores. Does not
import the optimizer, SciPy, NumPy or SymPy. No model inference or fitting.
"""
import argparse, gzip, hashlib, io, json, math, struct, time, zipfile
from fractions import Fraction as F
from pathlib import Path

def require(ok, code):
    if not ok: raise ValueError(code)

def fraction(v):
    return F(int(v['numerator']), int(v['denominator']))

def pin(raw):
    return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}

def floats(h, count):
    raw=bytes.fromhex(h);require(len(raw)==8*count,'WORD_COUNT')
    values=struct.unpack('<'+'d'*count,raw);require(all(map(math.isfinite,values)),'FINITE')
    return tuple(map(F,values))

def inputs(path):
    raw=path.read_bytes()
    require(pin(raw)=={'bytes':1080062,'sha256':'c8a335587e30959f6bd02e75f6bc98d91c7a28500131e03c27b82fd65fed2c65'},'ARCHIVE')
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        def one(suffix):
            names=[n for n in z.namelist() if n.endswith(suffix)];require(len(names)==1,'MEMBER')
            return z.read(names[0])
        q=one('data_q1/Q_TARGET_HALFSPACES.private.json')
        require(hashlib.sha256(q).hexdigest()=='e89958ebd9a79f5ad3e983ddb91390307a61c2f00669ea8e1b8674f60bb9b3eb','TARGETS')
        targets=json.loads(q)+json.loads(one('data_q1/TERMINAL_TARGETS.private.json'));bank={}
        for n in z.namelist():
            if '/data_q1/private_feature_bank/' not in '/'+n or not n.endswith('.jsonl.gz'):continue
            for line in gzip.decompress(z.read(n)).splitlines():
                r=json.loads(line);key=r['feature_ref'];require(key not in bank,'UNIQUE_FEATURE')
                h=floats(r['hidden49_f64le_hex'],49);s=floats(r['base_scores6_f64le_hex'],6)
                require(h[-1]==1 and all(-1<=x<=1 for x in h[:-1]),'TANH_AFFINE')
                action=min(r['legal'],key=lambda a:(-s[a],a))
                require(action==r['original_action'],'PARENT_ACTION')
                bank[key]=(h,s,r['legal'],action)
    require(len(bank)==1386 and len(targets)==377,'SCOPE')
    return bank,targets,pin(raw)

def rebuild(bank,targets,tick):
    planned={r['feature_ref']:r['target'] for r in targets if r['tick']==tick};rows=[];fixed=[]
    for key in sorted(bank):
        h,s,legal,old=bank[key];target=planned.get(key,old);require(target in legal,'TARGET_LEGAL')
        for rival in legal:
            if rival==target:continue
            terms={}
            for action,sign in ((target,1),(rival,-1)):
                if action in (1,2,3):
                    for j,v in enumerate(h):
                        if v:terms[(action-1)*49+j]=sign*v
            rhs=s[rival]-s[target];strict=rival<target
            if terms:rows.append((terms,rhs))
            elif not (0>rhs if strict else 0>=rhs):fixed.append((key,target,rival,rhs,strict))
    return rows,fixed,len(planned)

def verify(archive,proof_path):
    begin,cpu=time.perf_counter(),time.process_time();bank,targets,source=inputs(archive)
    raw=proof_path.read_bytes();proof=json.loads(raw);require(proof['archive']==source,'SOURCE_BINDING')
    cases=[]
    for case in proof['cases']:
        rows,fixed,changed=rebuild(bank,targets,case['tick'])
        require((len(rows),len(fixed),changed)==(case['variable_halfspaces'],len(case['fixed_terminal_obstructions']),case['changed_rows']),'CONSTRAINT_REBUILD')
        confirmed=[]
        for ray in case.get('solve',{}).get('exact_nullspace',{}).get('positive_proofs',[]):
            residual=[F()]*147;total=F();mass=F();seen=set()
            for item in ray['support']:
                index=item['row_index'];weight=fraction(item['lambda'])
                require(type(index) is int and 0<=index<len(rows) and index not in seen and weight>0,'DUAL_SUPPORT')
                seen.add(index);mass+=weight;terms,rhs=rows[index];total+=rhs*weight
                for j,v in terms.items():residual[j]+=weight*v
            require(mass==1 and all(v==0 for v in residual) and total>0,'EXACT_FARKAS_CONTRADICTION')
            require(total==fraction(ray['rhs_dot_lambda']),'RECORDED_RHS')
            confirmed.append({'positive_weights':len(seen),'sum_weights':'1','all_147_column_sums':'0','positive_rhs_display':float(total)})
        cases.append({'tick':case['tick'],'targets':changed,'protected_states':1386-changed,
                      'variable_halfspaces':len(rows),'fixed_terminal_obstructions':len(fixed),'verified_positive_rays':confirmed})
    require(any(c['verified_positive_rays'] for c in cases),'NO_VERIFIED_RAY')
    return {'schema':'hepta.wsp.independent-affine-obstruction.v1','passed':True,'archive':source,
            'retained_proof':pin(raw),'cases':cases,'new_LP_calls':0,'new_model_forwards':0,'TEST_reads':0,
            'scope':'exact saved-feature, saved-score affine increment; not all actual floating-point executions or nonlinear encoders',
            'wall_seconds':time.perf_counter()-begin,'CPU_seconds':time.process_time()-cpu}

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('archive','proof','output'):p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args();r=verify(a.archive,a.proof);a.output.write_text(json.dumps(r,indent=2,sort_keys=True)+'\n');print(json.dumps(r))
