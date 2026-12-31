"""Post hoc literal overlap and model-depth diagnostics on already scored streams."""
from collections import Counter
from pathlib import Path
import json,sys,subprocess,tempfile
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
import inputs
B=D.parent/'joint_books'
sys.path.insert(0,str(B))
import acquire


def classify(work):
    prior=json.loads(inputs.check(B/'BOOKS.json','a5bcf8e9dfeca8b3536ff0d74fccd624859f3471ae60944d697143614366cf5d'))
    sources={i:acquire.book(inputs.check(work/'books31'/(str(i)+'.txt'),prior[str(i)]['file']))
             for i in inputs.order}
    result={}
    for d in (8,9,64):
        sets=[]
        for stream in inputs.reg['streams']:
            counts=Counter()
            for part in stream:
                x=sources[part['id']][part['lo']:part['hi']]
                counts.update(x[i:i+d] for i in range(len(x)-d+1))
            sets.append(counts)
        a,b=sets
        both=a.keys()&b.keys()
        result[str(d)]=dict(common=len(both),a=sum(a[x] for x in both),b=sum(b[x] for x in both),
                            n_a=sum(a.values()),n_b=sum(b.values()))
    # Diagnostic only. Preserve the registered scores and remove common literals symmetrically here.
    reference=json.loads(inputs.check(D/'RESULTS.json','9e8039eca6e772e0b7cd81f8e51fdbe95200a6f9c062e83ba70d727a98c609ec'))
    scratch=work/'context_owner'
    scratch.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=scratch) as path:
        stage=Path(path)
        import run
        setup=inputs.setup(work,stage)
        np=run.np=inputs.np
        inputs.build(work,stage,setup)
        subprocess.run(['rustc','--edition','2024','-C','opt-level=3','-C','overflow-checks=on',
                        str(D/'main.rs'),'-o',str(stage/'predictor')],cwd=stage,check=True)
        books,old=inputs.bodies(work)
        # Do not depend on iteration order of the previous count loop.
        def spans(stream):
            snippets=[]
            for part in stream:
                raw=books[part['id']][part['lo']:part['hi']]
                snippets.append({raw[j:j+64] for j in range(len(raw)-63)})
            return set().union(*snippets)
        a0,b0=map(spans,inputs.reg['streams'])
        both_again=a0&b0
        assert len(both_again)==result['64']['common']
        for key,stream in zip(('A','B'),inputs.reg['streams']):
            data,strata=inputs.assemble(stream,books,old|both_again)
            r=run.invoke(stage,data,'control')
            assert inputs.sha(r[:,:336].tobytes())==reference['streams'][key]['forecast_record']
            scores=run.decode(r)
            result[key]={inputs.names[i]:run.metrics(scores[strata==3,i])
                for i in (7,8,9,17)}
            from motifs import split
            result['depth_'+key]=split(data,scores,(stage/'base').read_bytes(),stream)
    return result


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=2:raise SystemExit(1)
    print(json.dumps(classify(Path(sys.argv[1])),sort_keys=True,indent=1))
