"""Black-box checks via the documented JSON-lines interface in an empty deployment directory."""
import sys,json,subprocess,hashlib,base64
from pathlib import Path
D=Path(__file__).resolve().parent
def sha(b):return hashlib.sha256(b).hexdigest()
def pack(v):return json.dumps(v,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()
def run(directory):
    digest=json.loads((D/'HOUSE.json').read_bytes())['deployed']
    assert sha((directory/'model.json').read_bytes())==digest
    manifest=(directory/'manifest.json').read_bytes()
    for name,h in json.loads(manifest).items():assert sha((directory/name).read_bytes())==h
    command=[sys.executable,'-I','-B','engine/fact_port/serve.py','deps','model.json',digest]
    with subprocess.Popen(command,cwd=directory,stdin=subprocess.PIPE,stdout=subprocess.PIPE) as p:
        log=[]
        versions={}
        def send(obj):
            b=pack(obj) if type(obj)!=bytes else obj
            p.stdin.write(b+b'\n')
            p.stdin.flush()
            ans=p.stdout.readline()
            d=json.loads(ans)
            assert d['external_actions']==0 and d['authority']=='DENY_ALL'
            if 'state' in d:versions[d['lane']]=d['state']
            log.append(sha(b+ans))
            return d
        def op(code,lane='child',**kw):
            if code not in ('state','query'):kw.setdefault('expected',versions[lane])
            return send(dict(op=code,lane=lane,**kw))
        def check(text,label,lane='child'):
            d=op('query',lane,text=text,expected=versions[lane])
            assert d['answer']==label and (label is None)==(d['status']!='hypothesis'),(text,d)
            return d['relations']
        def reject(d):assert d['status']=='rejected'
        old=op('state','parent')['state']
        assert old=={'epoch':0,'id':digest}
        assert op('fork','parent',name='child')['state']==old
        assert op('fork','parent',name='sibling')['state']==old
        en='Who is the CEO of the employer of Arin Field?'
        cn='「青禾手册」的作者的雇主的首席执行官是谁？'
        q4='Which currency is used in the country of the headquarters of the developer of Cloud Recorder?'
        assert check(en,'Mira Lake')==[108,169]
        assert check(cn,'宁知松')==[50,108,169]
        assert check(q4,'Silver Mark')==[178,159,17,38]
        check('Who is the CEO of Arin Field?',None)
        check('「假 海星城」的所在国的货币是什么？',None)
        check('「海星城」的所在国的货币是什么？','青贝')
        check('「栖林工坊」的总部的所在国的货币是什么？','青贝')
        reject(op('drop','parent',index=4))
        conflict=op('add',group=[['Lumen Works','P169','Rowan Sky']])['state']
        check(en,None)
        check(en,'Mira Lake','parent')
        check(en,'Mira Lake','sibling')
        reject(op('drop',expected=old,index=4))
        second=op('drop',index=4)['state']
        check(en,'Rowan Sky')
        op('fork',name='grandchild')
        op('undo')
        check(en,None)
        after=op('undo')['state']
        assert after['id']==old['id'] and after['epoch']==4
        reject(op('query',expected=old,text=en))
        reject(op('undo'))
        check(en,'Mira Lake')
        check(en,'Rowan Sky','grandchild')
        # New names after the original model was built. A two-row update forms one transaction.
        total=0
        for i in range(12):
            actor='映湖'+str(700+i)
            org='天工'+str(410+i)
            target='意禾'+str(201+i)
            x='「'+actor+'」的雇主的首席执行官是谁？'
            y='Who is the CEO of the employer of '+actor+'?'
            check(x,None)
            op('add',group=[[actor,'P108',org],[org,'P169',target]])
            assert check(x,target)==check(y,target)==[108,169]
            check(cn,'宁知松')
            check(x,None,'sibling')
            op('undo')
            check(x,None)
            total+=1
        # Revoke the last active transaction too. Every query that requires a change must go quiet.
        for _ in range(7):op('drop','sibling',index=0)
        assert op('query','sibling',text=en)['status']=='inactive'
        check(cn,None,'sibling')
        for _ in range(7):op('undo','sibling')
        check(cn,'宁知松','sibling')
        check(en,'Mira Lake','sibling')
        assert versions['sibling']==dict(epoch=14,id=digest)
        for bad in [[],[['x','P0','y']],[['x','P17','a'],['x','P17','b']],[['Lumen Works','P169','Mira Lake']]]:
            reject(op('add',group=bad))
        reject(send(b'{"op":"state","lane":"child","lane":"parent"}'))
        reject(op('drop',index=True))
        assert versions['child']==dict(epoch=28,id=digest)
        check(en,'Mira Lake')
        phrase=send(dict(op='seed',input={'text':'jump after walk twice'}))
        assert phrase['result']['prediction']['actions']==['I_WALK','I_WALK','I_JUMP']
        sound=send(dict(op='tracks',input={'text':'设置闹钟 2028-02-29 08:16','timezone':'UTC'}))
        tracks=sound['result']['tracks']
        assert len(tracks)==7 and len({v['group'] for v in tracks.values()})==1
        for t in tracks.values():
            raw=base64.b64decode(t['base64'],validate=True)
            assert sha(raw)==t['sha256'] and len(raw)==t['size']
        p.stdin.close()
        assert not p.stdout.read() and p.wait(timeout=60)==0
    print(json.dumps(dict(log=sha(pack(log)),calls=len(log),transactions=total,
        initial=old,conflict=conflict,replacement=second,versions=versions,
        manifest=sha(manifest),tracks={k:t['size'] for k,t in tracks.items()}),sort_keys=True,indent=1))
if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    run(Path(sys.argv[1]).resolve())
