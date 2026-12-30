"""An external integer oracle, filesystem generation probes, Swing launch and receipts."""
import json,os,struct,hashlib,sys,tempfile,time,subprocess,re
from pathlib import Path
R=Path(__file__).resolve().parent
def sha(b):return hashlib.sha256(b).hexdigest()
def oracle(d):
    z=d.decode().strip().split('|')
    assert z[0]=='key'
    events=[(0,3,0)]
    words={'The key moves into the drawer.':1,'The key rests on the tray.':2,'Wait.':0,'Clear.':3}
    for line in z[1:]:
        age,_,s=line.partition(' ')
        events.append((int(age),words[s.removeprefix('Not ')],int(s.startswith('Not '))))
    src=b''.join(struct.pack('<QQQ',*q)for q in events)
    w=(R/'span.bin').read_bytes()
    assert sha(w)=='2addc6ce66101b26835d7dfc28e63ad433ba64c860302809c925fc88abddaa50'
    elf=sha((R/'libspan.so').read_bytes())
    assert elf=='70cd830bf519bded8b6e027ab13ca730780a4fcb9c9b396e0e583d54dcd7f5b9'
    hi,lo=struct.unpack_from('<QQ',w);b=r=1<<37;dst=b'';steps=[]
    last=age=0
    for dt,op,neg in events:
        if neg:op=0
        instant=op if op in [1,2] else 0
        if op:last=instant;age=0
        else:age+=dt
        if age>16:last=0
        x,g,c,y,v=struct.unpack_from('<5Q',w,16+40*(op*33+min(dt,32)))
        u,w2=(x*b+g*r+(c<<38)),(y*r+(v<<38))
        assert 0<=u<2**63 and 0<=w2<2**63
        b,r=u>>24,w2>>24
        out=1 if b>hi else 2 if b<lo else 0
        assert out==last
        dst+=struct.pack('<QQQ',b,r,out);steps.append(out)
    def expected(gen):
        val=last if gen==1 else instant
        name=['Key | location unconfirmed','Key | drawer','Key | tray'][val]
        proof=sha('|'.join(("19641eedfa82d97eb12ac6f9fe86a9868cbffb122b94867181b1b6887377254a",sha(w),sha(d),sha(src),sha(dst),sha(name.encode()))).encode())
        return val,name,proof
    return sha(src),sha(dst),steps[1:],expected

def check():
    d=(R/'span_fixture.txt').read_bytes()
    source,trace,states,expected=oracle(d)
    assert states==[1,1,0,2,2,0,1,2,0,1,0,2,0,1,1]
    cmds=[('select',-1),('init',0),('init',-1),('select',-1,'different'),
         ('select',-1,'unknown'),('select',-1,'weight'),('select',1),('select',-1),('retain',1),
         ('undo',2),('select',-1),('retain',-1),('reopen',2)]
    receipts={};logs=[]
    with tempfile.TemporaryDirectory(prefix='span_swing_',dir=R)as t:
        tmp=Path(t);panel=tmp/'panel.txt';w=tmp/'weights';mark=tmp/'receipt'
        def run(op,gen,bad='',ex=d,folder=tmp,chart=None):
            b=ex.replace(b'16 Wait.',b'17 Wait.')if bad=='different'else ex.replace(b'drawer',b'atrium')if bad=='unknown'else ex
            k=(R/'span.bin').read_bytes();w.write_bytes(k[:-1]if bad=='weight'else k)
            panel.write_bytes(b)
            marker=folder/'receipt'
            previous=marker.read_bytes()if marker.exists()else None
            t0=time.monotonic_ns()
            args=['java','-Djava.awt.headless=true','-XX:ActiveProcessorCount=2','-Xmx192m','-Djava.library.path='+str(R),'-cp',str(R/'classes'),'org.hepta.gate.SpanSwing',str(R/'process_gates.bin'),str(w),str(panel),str(folder),op]
            if chart:args.append(str(chart))
            p=subprocess.run(args,cwd=tmp,capture_output=True,text=True,timeout=35,env=dict(os.environ,HOME=t,TMPDIR=t))
            us=(time.monotonic_ns()-t0)//1000
            if p.returncode:raise ValueError(p.stderr[-1200:])
            parts=p.stdout.strip().split(',')
            frame=parts.pop();assert re.fullmatch('[0-9a-f]{64}',frame)
            if gen<0:
                assert parts==['REJECTED',sha(b'Request rejected')] and (marker.read_bytes()if marker.exists()else None)==previous
                name='Request rejected'
            else:
                a,c,_,expect=oracle(b)
                v,name,proof=expect(gen)
                assert len(parts)==8 and parts[:5]==[str(gen),str(v),'5',a,c]and parts[6:]==[proof,sha(name.encode())],(op,parts)
                stem=str(gen)+'|'+sha((R/'process_gates.bin').read_bytes())+'|'+sha(b)
                assert marker.read_text()==stem+'|'+sha(stem.encode())
                if op in ('retain','reopen'):assert marker.read_bytes()==previous
            result=','.join(parts)
            logs.append(dict(operation=op,generation=gen,control=bad,display=name,receipt=sha(result.encode()),frame=frame,cold_us=us))
            return result
        for args in cmds:
            op,g=args[:2]
            r=run(*args,chart=R/('span_'+op+'.png') if op in ('init','select','undo') and g>=0 else None)
            if g in receipts:assert r==receipts[g]
            receipts[g]=r
        saved=mark.read_bytes();mark.write_bytes(saved[:-1]);run('reopen',-1,'broken marker')
        for n,(place,delay) in enumerate([('drawer',17),('tray',16),('tray',17)]):
            folder=tmp/str(n);folder.mkdir()
            clause=b'The key moves into the drawer.'if place=='drawer'else b'The key rests on the tray.'
            ex=b'key|0 '+clause+b'|'+str(delay).encode()+b' Wait.\n'
            run('init',0,'edge',ex,folder)
            run('select',1,'edge',ex,folder)
    uniform=dict(input_sha=sha(d),features_sha=source,trace_sha=trace,sequence=states,expected=receipts)
    return uniform,dict(components=uniform,tests=logs,permissions='headless; own process and synthetic fixture only')
if __name__=='__main__':
    os.umask(0o077)
    r,t=check()
    for n,k in [('span_reference.json',r),('span_desktop.json',t)]:
        with (R/n).open('x')as h:json.dump(k,h,sort_keys=True)
        print(n,sha((R/n).read_bytes()))
