"""Read the controlled 123 binaries and the two pairs of logs on their original machine."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import re
import runpy

APPROVED={
    'step115/project115.py':'a64952a028871ec073ad2f68da0e4856f41a1d21f7bef8b6102b9591a9b575d9',
    'step87/audit/verify87.py':'f9565e6a93b8bdc82f7e604570c0fb49782527dddc5a63b35709e1577e7fc635'
}
CASES={'fresh':'fifth','revoke':'revoked'}
RETAINED='hepta-infer-worker-b04-retained'


def require(test, message):
    if not test:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def render(value):
    return (json.dumps(value,sort_keys=True,indent=2)+'\n').encode()


def workflow(raw, rules, case, filtered):
    name=rules['CASES'][case]
    data=raw.decode()
    head='test '+name+' ... '
    require(data.count(head)==1 and data.count('running 1 test\n')==1,'selector')
    require('panicked at' not in data and 'Verifications failed:' not in data and
            not re.search(r'^(?:warning|error):',data,re.M),'completed test')
    rows=[s.removeprefix(head) for s in data.splitlines() if 'B04_' in s]
    archived=rules['expected_trace'](case,True)
    require(len(rows)==len(archived)==(67 if case=='fifth' else 69),'phase count')
    ordered=[]
    stable=[]
    for number,(line,expected) in enumerate(zip(rows,archived,strict=True)):
        var=re.sub(r'remaining_ms=[0-9]+$','remaining_ms=*',line)
        stable.append(var)
        if 'verified_sha256=' not in line:
            var=re.sub(r'(?<==)[a-f0-9]{64}(?= |$)','*',var)
        var=re.sub(r'logits=\[[-0-9,\[\]]+\]$','logits=*',var)
        require(var==expected,'unexpected marker at '+str(number))
        ordered.append(var)
    grouped=[s for s in rows if s.startswith(('B04_GROUP ','B04_POPULATION request='))]
    require(len(grouped)==18 and sha('\n'.join(grouped).encode())==rules['TRACE_PIN'],'public group sequence')
    frames=[dict(x.split('=',1) for x in r.split()[1:]) for r in rows if r.startswith('B04_POPULATION request=')]
    require(len(frames)==8 and len({f['journal']for f in frames})==3,'three frames')
    require(all(r.endswith('journal='+frames[-1]['journal']) for r in rows if 'calls=8 frames=3 journal=' in r),
            'final journal')
    summary=re.findall(r'^test result: ok\. 1 passed; 0 failed; 0 ignored; 0 measured; (\d+) filtered out; finished in ([0-9.]+)s$',data,re.M)
    require(len(summary)==1 and data.count('test result: ')==1 and int(summary[0][0])==filtered,'denominator')
    [wait]=re.findall(r' remaining_ms=(\d+)$',data,re.M)
    require(0<int(wait)<=300000 and float(summary[0][1])*1000>=int(wait),'restart budget')
    return dict(selector=name,passed=1,filtered=filtered,markers=ordered,phase_count=len(rows),
                raw_sha256=sha(raw),raw_bytes=len(raw),duration_seconds=summary[0][1],
                cooldown_ms=int(wait),stable_rows_sha256=sha('\n'.join(stable).encode()),
                grouped_sha256=rules['TRACE_PIN'])


def project(root):
    for path,pin in APPROVED.items():
        require(sha((root/path).read_bytes())==pin,'reviewed verifier source')
    m=runpy.run_path(str(root/'step115/project115.py'))
    r=runpy.run_path(str(root/'step87/audit/verify87.py'))
    build=m['project'](root,build_only=True)
    identity=sha(render(build))
    require(identity=='d9c1c4de544f7578a8c2e02eda1462dc9f4e0cee70c1a2600aa6c2850768da47','same 115 build')
    binaries=build['binaries']
    where=root/'step123/regression/debug'
    expected=dict(binaries)
    prior=root/'step79dispatch/build/debug'
    ordinary=root/'step115/build/artifacts/debug'
    expected[RETAINED]=dict(bytes=94541832,sha256=r['RETAINED'])
    require(not os.path.lexists(ordinary/RETAINED),'retained worker absent from 115')
    seen={p.relative_to(where).as_posix() for p in where.rglob('*')if not p.is_dir()}
    require(seen==set(expected),'exact programs')
    copies={}
    for name,info in expected.items():
        source=(prior if name==RETAINED else ordinary)/name
        dst=where/name
        require(m['pin'](source)==m['pin'](dst)==info,'same bytes')
        require(not source.samefile(dst) and dst.stat().st_mode&0o777==0o700,'independent executable copy')
        copies[name]={**info,'different_inode':True,'origin':'retained' if name==RETAINED else 'build115'}
    result=dict(build_sha256=identity,copies=copies,retained_in_115=False,
                chain=build['receiver'],tree=build['tree'],cases={})
    sessions=set()
    ex=root/'step106/export'
    for suffix,kind in CASES.items():
        observed=[]
        for stage,count in [('108',25),('123',26)]:
            rid='native'+stage+suffix
            caller=(root/'step79dispatch'/rid/'caller.log').read_bytes()
            marked=workflow(caller,r,kind,count)
            chain,tag=m['command_proof'](ex,rid)
            require(tag not in sessions,'independent session marker')
            sessions.add(tag)
            observed.append((marked,chain))
        (old,earlier),(current,now)=observed
        require(current['markers']==old['markers'] and current['stable_rows_sha256']==old['stable_rows_sha256'],
                'side-by-side comparison of every marker except the variable waiting interval')
        require(current['raw_sha256']!=old['raw_sha256'],'different logs')
        require(earlier['report_sha256']!=now['report_sha256'] and
                all(v==now[k] for k,v in earlier.items() if k!='report_sha256'),'same outcomes')
        result['cases']['native123'+suffix]=dict(caller=current,
           baseline={k:v for k,v in old.items() if k!='markers'},receiver=now,
           previous_report=earlier['report_sha256'])
    result['distinct_session_tags']=len(sessions)
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root',type=Path)
    print(render(project(parser.parse_args().root.resolve(strict=True))).decode(),end='')
