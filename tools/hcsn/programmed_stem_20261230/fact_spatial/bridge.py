"""Old readers at the visible-text interface, with unchanged local dependencies."""
from pathlib import Path
import sys,json
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from stage import E,T,S,sha,need,old_facts,examples,corpus,summarize

# The two old packages both use the unqualified module name "source".
# Bind the original StepGame helper only for the duration of importing its modules.
p=E/'step_field'
need(sha((p/'source.py').read_bytes())=='0c48209c09e67af12a6adde7c4b9dff06f24c1686057fab265c3a1b85b26c6a8','step helpers')
need(sha((p/'SOURCE.json').read_bytes())=='d333bdfc2ed696e851f8bbb0094c36cb6712b2344645aecd45306727342c8fee','step index')
import step_field.source as SS
saved={n:sys.modules.get(n) for n in ('source','lex')}
try:
    sys.modules['source']=SS
    import step_field.lex as L
    sys.modules['lex']=L
    import step_field.field as F
finally:
    for n,prior in saved.items():
        if prior is None:sys.modules.pop(n,None)
        else:sys.modules[n]=prior


def unadapted(story,q,roles):
    # Same operation order as the initial StepGame reader. No rephrasing.
    edges=[L.translate(L.clause(text),roles) for text in story]
    f=F.compile_field(e for e in edges if e is not None)
    ans=f.predict(L.query(q))
    return (None,ans) if ans in ('query','conflict','disconnected') else (ans,'ok')


def original(buf,roles):
    messages=list(T.view(buf))
    out=old_facts(messages)
    out['step_field']=[unadapted(s,q,roles['hia48']) for s,q in examples(messages)]
    return out


def benchmark(raw,split):
    roles,clock=L.vocab()
    pending=[(i,f,original(f,roles)) for i,f in corpus(raw,split)]
    report={}
    for i,f,preds in pending:
        labels=T.gold(f)
        need(len(labels)==1000,'denominator')
        report[i]=dict(n=len(labels),file=sha(f),arms={k:summarize(p,labels) for k,p in preds.items()})
    return dict(source=S.PIN,split=split,tasks=report,clock=clock)


if __name__=='__main__':
    result=benchmark(S.obtain(sys.argv[1]),'train')
    with Path(sys.argv[2]).open('x') as target:
        target.write(json.dumps(result,indent=1,sort_keys=True)+'\n')
    print(result)
