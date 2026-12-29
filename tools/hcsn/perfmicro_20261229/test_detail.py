"""Exercise both schedulers' combined verifier with valid and broken example clocks."""
import ast,json,sys
from pathlib import Path
from compose import dec,extract,sha,require
from augment import CARGO,AUTH,OWNER,TERMINAL,MARKS,CALL,NEW,DEV

def test(folder,manifest,original,public):
    assembly=json.loads(manifest.read_bytes())
    for name,h in assembly['files'].items():
        require(sha((folder/name).read_bytes())==h,'file hash')
    _,base=extract((original/'restore.py').read_text())
    _,new=extract((folder/'restore.py').read_text())
    _,compact=extract((folder/'install.py').read_text())
    require(new['patch']==compact['patch'] and new['extra']==compact['extra'],'compact equivalence')
    for p,v in new['patch'].items():
        data=dec(v)
        require(assembly['rust'][p]==sha(data),'Rust digest')
        if p==CARGO:
            require(data==(public/'codex-rs'/p).read_bytes()+DEV.encode(),'linux-time')
        elif p in MARKS:
            before=dec(base['patch'][p]) if p==OWNER else (public/'codex-rs'/p).read_bytes()
            raw=data.decode()
            if p==AUTH:
                require(raw.endswith(NEW),'clock helper')
                raw=raw.removesuffix(NEW)
            marks=[line.strip() for line in raw.splitlines() if CALL in line]
            require(sorted(marks)==sorted(f'{CALL}("{m}");' for _,m in MARKS[p]),'added points')
            require(''.join(l for l in raw.splitlines(keepends=True) if CALL not in l).encode()==before,'changed behavior')
        else:require(v==base['patch'][p],'unrelated source')
    diff=[p for p,v in new['extra'].items() if v!=base['extra'].get(p)]
    require(sorted(diff)==['protocol/nanos.py','protocol/prepare130.py'],'unrelated protocol')
    source=lambda k:dec(new['extra']['protocol/'+k][1]).decode()
    [order]=[e.value.func.value.value.split() for e in ast.parse(source('reg96_tickcheck.py')).body
             if isinstance(e,ast.Assign) and e.targets[0].id=='ORDER']
    ctx={}
    exec(compile(source('nanos.py'),'nanos.py','exec'),ctx)
    names=ctx['timeline'](order)
    require(len(names)==131 and sum(kind=='SUBPOINT' for kind,_ in names)==92,'marker count')
    rejects=0
    def reject(call):
        nonlocal rejects
        try:call()
        except ValueError:rejects+=1
        else:raise AssertionError('false pass')
    for mode in ('R','T'):
        logs=[]
        phases={k:[[]] for k in ('B','B2','C')}
        for i in range(2):
            lines=['EXECUTOR '+{'R':'two','T':'current'}[mode]]
            for j,(kind,label) in enumerate(names):
                t=(i+1)*(j+1)*7
                if kind=='CPUPOINT':
                    lines.append('ACCOUNT '+label+' 0 0 0 0')
                lines.append(kind+' '+label+' '+str(t))
                if label in phases:phases[label][0].append(t+1)
            logs.append(('\n'.join(lines)+'\n').encode())
        def analyze(examples,ph=phases):
            return ctx['summarize'](mode,examples,order,dict(phases=ph),3,'01'*32)
        row=analyze(logs)
        require(row['detail']['segments_ns']==[21]*131 and row['terminal_parent_ns']==21*131
                and sum(row['merged_parent_ns'].values())==sum(row['detail']['exclusive_parent_cpu_ns'].values())
                and row['marker_count']==78 and row['detail']['extra_marks']==184,'accounting')
        sample=logs[0].splitlines(keepends=True)
        indices=[i for i,s in enumerate(sample) if s.startswith(b'SUBPOINT ')]
        for i in indices:
            prefix=sample[i].rsplit(b' ',1)[0]+b' '
            for fix in (b'',sample[i]*2,prefix+b'-5\n',prefix+b'999999999999999999999\n',
                        b'SUBPOINT different 11\n',prefix+b'1\n',prefix+b'001 2\n'):
                s=sample.copy()
                s[i]=fix
                reject(lambda:analyze([b''.join(s),logs[1]]))
        swapped=sample.copy()
        a,b=indices[:2]
        swapped[a],swapped[b]=sample[b],sample[a]
        reject(lambda:analyze([b''.join(swapped),logs[1]]))
        reject(lambda:analyze([logs[0].replace(b'EXECUTOR ',b'EXECUTOR wrong-'),logs[1]]))
        reject(lambda:analyze([logs[0].replace(b'ACCOUNT ',b'NOTE ',1),logs[1]]))
        for label in phases:
            reject(lambda:analyze(logs,{**phases,label:[[0,0]]}))
        reject(lambda:ctx['decompose'](logs,order,[0]*39))
    return dict(arms=2,lanes_per_arm=2,valid_cases=2,invalid_rejected=rejects,
                marker_count_per_lane=131,additional_per_lane=92,unmodified_test_bodies=True,
                same_condensed_bundle=True,agentd_run=False,qualification=False)
if __name__=='__main__':
    print(json.dumps(test(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
