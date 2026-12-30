"""Send requests over the installed line protocol, decode the bytes, edit only a new child."""
from pathlib import Path
from hashlib import sha256
import json,sys,subprocess
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from survey import verify,Second,First,pack,parse,sha
from modal_child.alphabet import ADDRESS
def run(sha_model):
    d=Path('model.json')
    assert sha(d.read_bytes())==sha_model
    cfg=[sys.executable,'-I','-B','engine/modal_family/speak.py','deps','model.json',sha_model]
    p=subprocess.Popen(cfg,stdin=subprocess.PIPE,stdout=subprocess.PIPE)
    traces=[]
    def case(lane,op,**kw):
        obj=dict(op=op,lane=lane,**kw)
        p.stdin.write(pack(obj)+b'\n')
        p.stdin.flush()
        t=parse(p.stdout.readline())
        assert t['authority']=='DENY_ALL' and t['external_actions']==0
        if op=='spell':verify(t,obj['text'],kw.get('output','v2'))
        traces.append([op,sha(pack(obj)),sha(pack(t))])
        return t
    names={'「青禾手册」的作者的雇主的首席执行官是谁？':'宁知松',
        '「海星城」的所在国的货币是什么？':'青贝',
        'Who is the CEO of the employer of Arin Field?':'Mira Lake',
        'Which currency is used in the country of the headquarters of the developer of Cloud Recorder?':'Silver Mark',
        '「Lumen Works」的总部的所在国的货币是什么？':'Amber Crown',
        'Who is the CEO of Arin Field?':None}
    digests=[]
    for question,label in names.items():
        a,b=[case('parent','spell',text=question,output=v) for v in ('v1','v2')]
        assert a['answer']==b['answer']==label
        if label:
            assert a['media']['digest']==b['media']['digest']
            assert case('parent','digest',text=question)['media']['digest']==b['media']['digest']
            digests.append(b['media']['digest'])
        else:assert 'media' not in a and 'media' not in b
    q=list(names)[2]
    old=case('parent','state')['state']
    first=case('parent','fork',expected=old,name='child')['state']
    assert case('child','spell',text=q)['answer']==names[q]
    empty=case('child','drop',expected=first,index=4)['state']
    assert not case('child','spell',text=q)['answer']
    value='Élá Šėćøš'
    group=[['Lumen Works','P169',value]]
    now=case('child','add',expected=empty,group=group)['state']
    t=case('child','spell',text=q)
    assert t['answer']==value and t['media_status']=='checked'
    z=case('child','spell',text=q,output='v1')
    assert z['answer']==value and z['media_status']=='unavailable'
    assert case('child','undo',expected=empty)['status']=='rejected'
    assert case('parent','spell',text=q)['media']['digest']==digests[2]
    state=case('child','undo',expected=now)['state']
    assert state['id']==empty['id'] and state['epoch']>empty['epoch']
    undone=case('child','undo',expected=state)['state']
    assert undone['id']==first['id'] and undone['epoch']>first['epoch']
    assert case('child','spell',text=q)['media']['digest']==digests[2]
    assert case('parent','state')['state']==old
    p.stdin.close()
    assert p.wait(timeout=15)==0
    f=First()
    g=Second()
    chars=sorted(ADDRESS)
    assert len(chars)==108
    # Surround spaces, which may not form a one-character answer.
    ss=['A'+c+'B' for c in chars]
    deep='Élá Šėćøš'*4+'Abcd'
    assert len(deep)==40
    ss+=[deep]
    live=[g.digest(g.spell(s)) for s in ss]
    assert len(set(live))==109
    shared=0
    for s,ds in zip(ss,live,strict=True):
        try:ds0=f.digest(f.spell(s))
        except ValueError:continue
        shared+=1
        assert ds0==ds
    assert shared==100
    for invalid in ('',deep+'a','字',' x','x '):
        try:g.spell(invalid)
        except ValueError:continue
        raise AssertionError
    print(json.dumps(dict(image=sha_model,calls=len(traces),stream=sha(pack(traces)),examples=digests,
          union=len(chars),old=shared,max_symbols=len(deep),alphabet_stream=sha(pack(live)),
          child_track=t['media']['digest'],back=first['id']==undone['id'],parent=old['id']),sort_keys=True,indent=1))
if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    run(sys.argv[1])
