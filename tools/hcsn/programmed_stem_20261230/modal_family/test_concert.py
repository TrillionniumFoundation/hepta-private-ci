"""Verify the staged Python/HIA line interface, including the child and a stale revision."""
import base64,json,subprocess,sys
from pathlib import Path
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from survey import pack,parse,sha,verify

Q=[
 ('Who is the CEO of the employer of Arin Field?','Mira Lake'),
 ('「Lumen Works」的总部的所在国的货币是什么？','Amber Crown'),
 ('Which currency is used in the country of the headquarters of the developer of Cloud Recorder?','Silver Mark'),
 ('「青禾手册」的作者的雇主的首席执行官是谁？','宁知松'),
 ('「海星城」的所在国的货币是什么？','青贝'),
 ('Who is the CEO of Arin Field?',None)]
def run(dest=None):
    target=json.loads((D/'STAGE.json').read_bytes())
    manifest=Path('manifest.json').read_bytes()
    assert sha(manifest)==target['manifest']
    for k,v in json.loads(manifest).items():assert sha(Path(k).read_bytes())==v
    model=target['model']
    assert sha(Path('model.json').read_bytes())==model
    args=[sys.executable,'-I','-B','engine/modal_family/concert.py','deps','model.json',model]
    records=[];calls=[];audio=[]
    with subprocess.Popen(args,stdin=subprocess.PIPE,stdout=subprocess.PIPE) as proc:
        try:
            def ask(lane,op,**kw):
                raw=pack(dict(lane=lane,op=op,**kw))
                proc.stdin.write(raw+b'\n');proc.stdin.flush()
                rec=parse(proc.stdout.readline())
                assert rec['external_actions']==0 and rec['authority']=='DENY_ALL'
                calls.append((op,sha(raw),sha(pack(rec))))
                return rec
            def pair(lane,q,label):
                a=ask(lane,'render',text=q)
                b=ask(lane,'catalogue',text=q)
                assert a['answer']==b['answer']==label
                assert a['state']==b['state'] and a['receipt']==b['receipt']
                assert verify(a,q,'v2')==b.get('media',{}).get('digest')
                assert set(a['speech'])==set(b['speech'])
                ds=[]
                for key,t in a['speech'].items():
                    sample=base64.b64decode(t['base64'],validate=True)
                    assert sample[:4]==b'RIFF' and len(sample)==t['bytes']
                    assert sha(sample)==t['digest']==b['speech'][key]['digest']
                    assert 'base64' not in b['speech'][key]
                    ds.append([key,t['head'],t['digest']])
                    audio.append(len(sample))
                ds.sort()
                assert a['receipt']==sha(pack([a['state'],lane,q,label,a['status'],a['relations'],
                    a.get('link'),a['output'],ds]))
                records.append([q,a])
            for q,label in Q:pair('parent',q,label)
            q,label=Q[0]
            old=ask('parent','state')['state']
            child=ask('parent','fork',name='bud',expected=old)['state']
            dropped=ask('bud','drop',index=4,expected=child)['state']
            name='Élá Šėćøš'
            changed=ask('bud','add',expected=dropped,group=[['Lumen Works','P169',name]])['state']
            pair('bud',q,name)
            assert ask('bud','render',text=q,expected=child)['status']=='rejected'
            back=ask('bud','undo',expected=changed)['state']
            same=ask('bud','undo',expected=back)['state']
            assert same['id']==old['id'] and same['epoch']>old['epoch']
            pair('bud',q,label)
            assert ask('parent','state')['state']==old
        finally:
            proc.stdin.close()
            assert proc.wait(timeout=30)==0
    raw=pack(records)
    result=dict(requests=len(calls),examples=len(records),payload=len(raw),digest=sha(raw),
        trace=sha(pack(calls)),speech_bytes=sum(audio),clips=len(audio),root=old,restored=same,
        tracks=[list(x['speech']) for _,x in records])
    print(json.dumps(result,sort_keys=True,indent=1),flush=True)
    if dest:
        with Path(dest).open('xb') as out:out.write(raw)
if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    run(*sys.argv[1:])
