"""Replay only the two frozen public context and scoring functions with instrumented predictions."""
import sys,ast,random,types,zlib,json
from pathlib import Path
from contexts import contexts,decoder,TASKS
from prepare import SCORE,sha
from prompts import panels
def reference(src,questions):
    assert sha(src)==SCORE
    node=ast.parse(src)
    allowed=('assoc_contexts','assoc_metrics')
    body=[]
    for item in node.body:
        if isinstance(item,ast.Assign) and isinstance(item.targets[0],ast.Name) and item.targets[0].id in ('NOUNS','ADJS'):
            body.append(item)
        if isinstance(item,ast.FunctionDef) and item.name in allowed:
            assert not item.decorator_list
            body.append(item)
    assert len(body)==4
    code=compile(ast.Module(body,[]),filename='filtered-assoc',mode='exec')
    def practice(name):
        assert name=='gsm8k_test'
        return questions
    scope=dict(F=types.SimpleNamespace(practice=practice),random=random)
    exec(code,scope)
    return scope
def check(scorer,path):
    data=path.read_bytes()
    assert sha(data)=='cbbe3564078b46ff87936c011c25aa7b5d67d289ae0d752e2a02c8c9fbe13198'
    d=json.loads(zlib.decompress(data))
    questions=[None]*1319
    for i,part in [(600,d['head']),(700,d['nll'])]:
        questions[i:i+len(part)]=[dict(question=q) for q in part]
    u=reference(scorer.read_bytes(),questions)
    records={}
    for k in TASKS:
        groups,words,labels=contexts(d,k)
        batches=[];nll=[]
        def predict(t,m,p):
            j=len(batches)
            assert groups[j]==p
            batches.append(len(p))
            return [words.index(y) if (y:=decoder(s,TASKS[k])) else -1 for s in p]
        def nll_for(t,m,p):
            assert d['nll']==p
            nll.append(len(p))
            return .125
        def encode(label,add_special_tokens):
            assert not add_special_tokens
            return [words.index(label)]
        u.update(last_argmax=predict,mean_nll=nll_for)
        result=u['assoc_metrics'](types.SimpleNamespace(encode=encode),None,d['keys'][k])
        assert result['false_pos']==0 and result['hit']==(.5 if 'colour' in k else 1.)
        assert nll==[100] and batches==list(map(len,groups))
        assert len(labels)==sum(batches[:-1])
        actual=set(sum(groups,[]))
        for flag in (False,True):
            _,p,_,n=panels(k,flag)
            assert not actual.intersection(p+n)
        records[k]=dict(sizes=batches,nll=nll,hit=result['hit'],fp=result['false_pos'],
                        inputs=sha((json.dumps(sum(groups,[]),separators=(',',':'))+'\n').encode()))
    return records
if __name__=='__main__':
    assert __debug__
    r=check(Path(sys.argv[1]),Path(sys.argv[2]))
    print(json.dumps(r,sort_keys=True,indent=2))
