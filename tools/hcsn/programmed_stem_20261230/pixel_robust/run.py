"""Local headless replay. Only temporary source copies under this directory are instrumented."""
from pathlib import Path
from collections import Counter
import json,sys,subprocess,tempfile,hashlib

ROOT=Path(__file__).resolve().parent
OLD=ROOT.parent/'pixel_cell'
SPARSE=ROOT.parent/'pixel_sparse'
SOURCES=[OLD/(p+'.java') for p in ('Eye','Lens','Lab','Desktop')]
FILES=SOURCES+[SPARSE/'Sparse.java',SPARSE/'WITNESS.txt',ROOT.parent/'pixel_probes'/'README_ZH.md']+[
    ROOT/name for name in ('Robust.java','PixelFault.java','RunSwing.java','run.py','PROTOCOL_ZH.md')]
LOCK=ROOT/'LOCK.json'
JAVA=['java','-Xmx192m','-Djava.awt.headless=true']
PKG='lab.hepta.eye.'
COUNTS='good wrong stores taps clears undo edits seen empty done reset trace first probes corrections refreshes readbacks weightActions dictActions'.split()


def manifest():
    return {str(p.relative_to(ROOT.parent)):hashlib.sha256(p.read_bytes()).hexdigest() for p in FILES}


def replace(s,old,new):
    assert s.count(old)==1,old
    return s.replace(old,new)


def instrument(tmp):
    d=replace((OLD/'Desktop.java').read_text(),'    private Desktop() {',
        '    static Desktop testCanvas(){return new Desktop();}\n    private Desktop() {')
    (tmp/'Desktop.java').write_text(d)
    lab=replace((OLD/'Lab.java').read_text(),'mode==1 || mode==2','mode==1 || mode==2 || mode==5')
    lab=replace(lab,'saved=fault==3 ?', 'saved=(fault==3 || fault==5) ?')
    a,b=lab.index('    static int[] trial('),lab.index('    static String suite(')
    extra=[]
    for controller in ('Robust','Sparse'):
        trial=replace(lab[a:b],'int[] trial(','int[] trial'+controller+'(').replace('Eye',controller)
        trial=replace(trial,'need(eye.edits==0 || edited!=before);',
            'need(eye.terminal() && eye.scrubbed() && edited==before && eye.edits==eye.readbacks);')
        counts=',first(lab),eye.probes,'
        counts+=('eye.corrections,eye.refreshes,eye.readbacks,eye.weightActions,eye.dictActions'
                 if controller=='Robust' else '0,0,eye.readbacks,0,0')
        extra.append(replace(trial,'.hashCode()};','.hashCode()'+counts+'};'))
    extra.append('    private static int first(Lab t) {return t.firstSaved==null?-1:Integer.parseInt(t.firstSaved);}\n')
    (tmp/'Lab.java').write_text(lab[:b]+''.join(extra)+lab[b:])
    return [*SOURCES[:2],tmp/'Lab.java',tmp/'Desktop.java',SPARSE/'Sparse.java',
            *[ROOT/(name+'.java') for name in ('Robust','PixelFault','RunSwing')]]


def compile_java(path,source):
    cmd=JAVA+['-m','jdk.compiler/com.sun.tools.javac.Main','-source','8','-target','8',
        '-Xlint:all,-options','-proc:none','-classpath',str(path),'-d',str(path),*map(str,source)]
    subprocess.run(cmd,cwd=path,check=True)


def run_java(path,cls,*args):
    return subprocess.check_output(JAVA+['-cp',str(path),PKG+cls,*map(str,args)],cwd=path,text=True)


def summarize(data):
    groups={}
    rows={}
    witness={}
    pairs=Counter()
    lifecycle=Counter()
    for line in data.splitlines():
        g,seed,goal,arm,m,n,index,col,y,seq,changes,raw,trace,check=line.split('\t')
        mode,noise=int(m),int(n)
        label=g+('_'+m+'_'+n if g=='raw' else '')
        key=label,seed,goal,index,col,y
        v=json.loads(raw)
        assert len(v)==len(COUNTS)
        z=dict(zip(COUNTS,v))
        assert z['taps']==len(seq) and z['seen']==len(seq)+1 and z['reset']==1
        assert z['edits']==z['readbacks'] and z['good']+z['wrong']<=1
        assert z['first']==-1 if not z['stores'] else z['first']>=0
        assert arm not in rows.setdefault(key,{})
        rows[key][arm]=(v,seq,trace,int(changes))
        if int(check):lifecycle[arm]+=1
        bucket=groups.setdefault(label,{}).setdefault(arm,dict(n=0,taps=Counter(),counts=Counter()))
        bucket['n']+=1
        bucket['taps'][len(seq)]+=1
        d=bucket['counts']
        for name,val in z.items():
            if name not in ('trace','first'):d[name]+=val
        d['reported_done_bad']+=z['done']-z['good']
        d['dirty']+=1-z['empty']
        d['glyph_changes']+=int(changes)
        if arm in ('WEIGHT','DICT','NO_EDIT'):
            assert z['taps']<=20
        if g.startswith('one_'):assert int(changes)==1
        if goal=='0000' and g in ('first4','permanent','icon') or (
                goal=='0000' and g=='raw' and mode in (1,5) and noise==0):
            witness.setdefault(label,{})[arm]=dict(actions=seq,seed=int(seed),changes=int(changes),
                actual=trace.split('/')[0],visible=trace.split('/')[1],counts=z)
    for (label,seed,goal,index,col,y),byarm in rows.items():
        if not label.startswith('one_'):
            assert set(byarm)==({'WEIGHT','DICT','NO_EDIT','EARLY','FIXED'} if label.startswith('raw_')
                             else {'WEIGHT','DICT','EARLY','FIXED'})
        if 'WEIGHT' in byarm or 'DICT' in byarm:
            v,*one=byarm['WEIGHT']
            t,*two=byarm['DICT']
            pairs['weight_dict']+=1
            pairs['same']+=int(one==two and v[:-2]==t[:-2] and v[-2:]==t[-2:][::-1])
        if label.startswith('raw_5_'):
            healthy=rows[('raw_1_'+label[-1],seed,goal,index,col,y)]
            for arm in ('WEIGHT','DICT'):
                pairs['hidden']+=1
                pairs['hidden_same_visible']+=int(healthy[arm][1:]==byarm[arm][1:])
    assert lifecycle=={'WEIGHT':8,'DICT':8}
    for arm in ('WEIGHT','DICT'):
        expected=dict(probe_new=10,probe_old=13,entry_new=3,entry_old=3,pre=4,post=4)
        for label,count in expected.items():assert groups['one_'+label][arm]['n']==8*9*count
    return dict(groups=groups,witness=witness,matched=pairs,lifecycle=lifecycle,
                trials=sum(len(v) for v in rows.values()),trace_sha256=hashlib.sha256(data.encode()).hexdigest())


def main():
    if sys.argv[1]=='freeze':
        with LOCK.open('x') as f:f.write(json.dumps(manifest(),sort_keys=True,indent=1)+'\n')
        return
    lock=LOCK.read_bytes()
    digest=hashlib.sha256(lock).digest()
    assert manifest()==json.loads(lock)
    seed=int.from_bytes(digest[:7],'big')
    with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
        clean,combined=Path(tmp)/'original',Path(tmp)/'combined'
        clean.mkdir()
        combined.mkdir()
        compile_java(clean,SOURCES)
        compile_java(combined,instrument(combined))
        controls=[]
        for ref in (701,247709):
            controls.append(run_java(clean,'Desktop',ref,'full')==run_java(combined,'Desktop',ref,'full'))
        assert all(controls)
        records=run_java(combined,'RunSwing',seed)
        report=summarize(records)
    assert manifest()==json.loads(lock)
    report.update(seed=seed,lock_sha256=digest.hex(),unmodified_controls=controls)
    with Path(sys.argv[1]).open('x') as f:f.write(json.dumps(report,sort_keys=True,indent=1)+'\n')


if __name__=='__main__':
    assert __debug__
    main()
