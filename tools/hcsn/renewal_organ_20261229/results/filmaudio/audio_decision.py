"""Gate checks for the sealed four-arm speech evaluation.
All predictions pinned together before invoking any individual scorer.
No individual cases are exported; assisted scores are excluded from gates.
"""
from pathlib import Path
import hashlib,json,sys,os,subprocess
HERE=Path(__file__).resolve().parent
ARMS=('renewal','raw','clock','shuffled')
HOPS=('1-hop','2-hop','3-hop')
SEAL='490e4bab5d9faf579bbbec0098c0eaf5c41f799535c44b0cc13d9ed457b64fdd'
PRED='4a2a41c154de5ad10d13e15892f52966b4f2eda1dfd2d0d1387ebfbdb1646faa'
SCRIPTS={'pilot_relation.py':'3e416a2868ae35d3845391e452d16be7068c3214baa1285a43cafb1654e1492f',
         'pilot_condition.py':'8ead9dfeb1bbced0b33f973155d9c5b13c5ab9c4f97b15582ec357738aef5e0b',
         'pilot_score.py':'57eb3062bbe12800c5f46f09b855c92da8dea1b96d2230f69bd905db82748571'}
def sha(b):return hashlib.sha256(b).hexdigest()
def need(ok):
    if not ok:raise ValueError('audio evaluation mismatch')
def verified(path,pin):
    need(path.is_file()and not path.is_symlink())
    b=path.read_bytes();need(sha(b)==pin)
    return b
def checks(answers,routes):
    def vs(a,k,strict):
        x=answers['renewal'][k]
        y=answers[a][k]
        need(x['n']==y['n']==(288 if k=='all'else 96))
        exact=x['exact_set']-y['exact_set']
        delta=x['macro_f1']-y['macro_f1']
        paths=routes['renewal'][k]['exact_path']-routes[a][k]['exact_path']
        return dict(vs=a,key=k,exact_delta=exact,macro_delta=delta,relation_delta=paths,
            both=(exact>0 and delta>0)if strict else(exact>=0 and delta>=0),
            relations=(paths>0)if strict else(paths>=0))
    pooled=[vs(a,'all',True)for a in ARMS[1:]]
    hops=[vs('raw',h,False)for h in HOPS]
    return dict(overall_strict=pooled,not_lower_by_hop=hops,
                answer_gate=all(x['both']for x in pooled+hops),
                relation_gate=all(x['relations']for x in pooled+hops))
def paths(directory):
    r=json.loads(verified(directory/'receipt.json',SEAL))
    need(r['program']==PRED and r['n']==288 and set(r['outputs'])==set(ARMS))
    d={}
    for a in ARMS:
        for field,tag in [('paths','relations'),('guesses','answers')]:
            p=directory/(a+'_'+tag+'.jsonl')
            pin=r['outputs'][a][field];verified(p,pin)
            d[a,tag]=(p,pin)
    return d
def run(source,pins,seed,projection,owner,submissions,output,mode):
    need(mode in ('score','check'))
    files=paths(submissions)
    for program,identity in SCRIPTS.items():verified(HERE/program,identity)
    outputs={};hashes={};answers={};routes={};aux={}
    for a in ARMS:
        outputs[a]={}
        for script,identity in SCRIPTS.items():
            tag='answers' if script=='pilot_score.py'else 'relations'
            query,digest=files[a,tag]
            dst=output/(a+'_'+tag+'_'+script.removesuffix('.py')+'.json')
            if mode=='score':
                cmd=[sys.executable,'-I','-B',HERE/script,source,pins,seed,projection,owner,query,digest,PRED]
                r=subprocess.run(cmd,capture_output=True,timeout=150)
                need(r.returncode==0)
                with dst.open('xb')as f:f.write(r.stdout)
            raw=dst.read_bytes();z=json.loads(raw);hashes[dst.name]=sha(raw)
            need(z.get('predictions',z.get('predictions_sha256'))==digest)
            if script=='pilot_score.py':
                need(z['scoring_sha256']==identity and z['program_sha256_as_declared']==PRED)
                answers[a]=z['scores']
            elif script=='pilot_relation.py':
                need(z['scorer']==identity and z['implementation_as_declared']==PRED)
                routes[a]=z['scores']
            else:
                need(z['code']==identity and z['program_sha256_as_declared']==PRED)
                aux[a]=z['predicted_path_plus_original_subject']
            outputs[a][tag]=digest
    return dict(program=sha(Path(__file__).read_bytes()),receipt=SEAL,predictions=outputs,output_identities=hashes,
                checks=checks(answers,routes),answers=answers,routes=routes,
                diagnostic_assisted_separate_from_both_gates=aux)
if __name__=='__main__':
    os.umask(0o077);need(len(sys.argv)==9)
    print(json.dumps(run(*map(Path,sys.argv[1:8]),sys.argv[8]),sort_keys=True,indent=2))
