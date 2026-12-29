"""Offline boundary timing arithmetic and fixed Git tree verification. Never executes Rust."""
from pathlib import Path
import base64,csv,hashlib,io,json,lzma,re,sys
D=Path(__file__).resolve().parent
ROOT='trillionnium/crates/trnm-data-availability/src/cell/discovery/'
DB=ROOT+'directory.rs'
TEST=ROOT+'directory/client_read_tests.rs'
SELECTOR='cell::discovery::directory::client_read_tests::local_snapshots_keep_owner_order_and_fresh_values_across_manifest_switches'
TRIAL='1c6f7321e50920971d633851913cc777cceb1a35'
CANDIDATE='f3cbc49a8c041cb79db24a43e48ce2712e328941'
def check(v,reason):
    if not v:raise ValueError(reason)
def h(b):return hashlib.sha256(b).hexdigest()
def oid(k,b):return hashlib.sha1(k+b' '+str(len(b)).encode()+b'\0'+b).hexdigest()
def load():
    buf=(D/'trace.xz64').read_bytes()
    check(h(buf)=='ca6cf9e090cefa8eafaddf1efcf5ebf8fe601d43ae2dee89f2c6f5220a141efa','wire')
    de=lzma.LZMADecompressor(memlimit=48*1024**2)
    data=de.decompress(base64.b64decode(buf.strip(),validate=True),max_length=550000)
    check(de.eof and not de.unused_data and h(data)=='f00a90c173d5fb6c0dd625213d8ab4130e233fd5d59e36ecb2b671f433980af7','payload')
    d=json.loads(data)
    check(h(d['check321'].encode())=='3e820d79fe8c511c7cba6c7d9e48d0c4157de0c3e6be857d63c932c595cae211','321 manifest')
    check(h(d['counts321'].encode())+'  operations.csv' in d['check321'],'counts reference')
    return d
def tree(d,leaf):
    visited=set()
    def go(prefix):
        visited.add(prefix)
        b=base64.b64decode(d['witness'][prefix],validate=True)
        i=0
        out=bytearray()
        while i<len(b):
            k=b.index(b'\0',i)
            mode,name=b[i:k].split(b' ',1)
            path=(prefix+'/' if prefix else '')+name.decode()
            item=b[k+1:k+21].hex()
            if path in d['witness']:
                before,after=go(path)
                check(mode==b'40000' and item==before,'tree')
                item=after
            if path==TEST:check(mode==b'100644' and item==oid(b'blob',d['test'].encode()),'identical test')
            if path==DB:
                check(mode==b'100644' and item=='c5753a4db29c50aad730049c1f547535d6d50d05','base')
                item=oid(b'blob',leaf.encode())
            out.extend(b[i:k+1]+bytes.fromhex(item))
            i=k+21
        return oid(b'tree',b),oid(b'tree',out)
    parent,updated=go('')
    check(visited==set(d['witness']) and parent==CANDIDATE,'public paths')
    return updated
def verify_sources(d):
    roots={}
    probes=[]
    check(h(d['test'].encode())=='26990e4cacc1b35092eb41452196c159f33d2f859eb4665a48f8311c83c0a735','same fixture')
    for name,base in (('candidate',CANDIDATE),('trial',TRIAL)):
        start=d['files']['plain-'+name]
        updated=d['files']['phase-'+name]
        roots['plain-'+name]=tree(d,start)
        check(roots['plain-'+name]==base,'original tree')
        marker='\n#[cfg(all(test, unix))]\nmod boundaries324 {'
        body,tail=updated.split(marker)
        patt=r'(?m)^([ ]*)#\[cfg\(all\(test, unix\)\)\]\n\1((?:let mut b324 = |b324\.)[^\n]+;)\n'
        check(re.sub(patt,'',body)==start,'probe-only diff')
        statements=[parts[1] for parts in re.findall(patt,body)]
        check(len(statements)==27,'boundary count')
        probes.append((statements,tail))
        tag='phase-'+name
        roots[tag]=tree(d,updated)
        check(f"instrumented {tag} {roots[tag]} {oid(b'blob',updated.encode())} {h(updated.encode())}" in d['main'],'tree match')
    check(probes[0]==probes[1],'same instrumentation')
    check(tree(d,d['failed'])=='8ff0e950cb79f07ca0d79540621af5defd4abbf4','failed timer tree')
    for key in roots:
        [row]=[ln.split() for ln in d['main'] if ln.startswith('program '+key+' ')]
        check(row[2:]==[roots[key],d['images']['records-'+key],'1011','5dd991437efd717cff7acad3a2c5a6c00c8fbb24d2149892c61c559991316f42'],'image and roster')
    check(d['main'][-1]=='terminal phase '+roots['phase-trial'],'terminal')
    return roots
FIELDS=['setup','initial','materialize_or_mutate','clock','validate','commit','readback_setup','readback_rows','readback_wait','readback_commit','finish','overall']
def check_commands(d):
    labels=['plain-candidate-dev','plain-candidate-build','plain-trial-dev','plain-trial-staged','plain-trial-build']
    order=['candidate','trial','trial','candidate']
    labels+=[f'plain-{i}-{tag}'for i,tag in enumerate(order)]
    labels+=['timed-candidate-dev','timed-candidate-staged','timed-candidate-build',
             'phase-candidate-dev','phase-candidate-staged','phase-candidate-build',
             'phase-trial-dev','phase-trial-staged','phase-trial-build']
    labels+=[f'phase-{i}-{tag}'for i,tag in enumerate(order)]
    check([r['log'] for r in d['commands']]==[k+'.log' for k in labels],'full order')
    reference=list(csv.DictReader(io.StringIO(d['counts321'])))
    check(len(reference)==57,'reference shape')
    rows=[]
    proc=[]
    for label,c in zip(labels,d['commands']):
        body=c['masked']
        check(c['rc']==(101 if label=='timed-candidate-build' else 0),'status')
        check(h(body.encode())==c['masked_sha256'],'transcript')
        if '<work>' not in body and '<HOME>' not in body:check(h(body.encode())==c['sha256'],'raw')
        if label.endswith('-build'):
            check(c['cmd']==['cargo','test','--locked','--offline','--manifest-path','trillionnium/Cargo.toml',
                      '-p','trnm-data-availability','--all-features','--lib','-j','1','--no-run'],'build')
            if c['rc']:check(body.count('error[E0658]')==3,'compile-only instrumentation failure')
            continue
        if label.endswith(('-dev','-staged')):
            mode='--'+label.split('-')[-1]
            check(c['cmd']==['bash','scripts/project-preflight.sh',mode]and json.loads(body)['result']=='PASS','preflight')
            continue
        group,pos,tag=label.split('-')
        check(c['cmd']==[f'<work>/records-{group}-{tag}',SELECTOR,'--exact','--test-threads=1','--nocapture'],'exact')
        check('test result: ok. 1 passed; 0 failed; 0 ignored; 0 measured; 1010 filtered out;'in body,'passed')
        check('test '+SELECTOR+' ...' in body,'named')
        stamps=[ln.partition('DIR324 ')[2].split() for ln in body.splitlines() if 'DIR324 ' in ln]
        check(len(stamps)==(57 if group=='phase' else 0),'operations')
        proc.append(dict(group=group,position=pos,version=tag,elapsed_ns=c['elapsed_ns'],instrumented=len(stamps)))
        for prior,x in zip(reference,stamps):
            check(len(x)==15 and x[:3]==[prior['op'],prior['rows'],prior['revision']],'prior operation alignment')
            spans=dict(zip(FIELDS,map(int,x[3:])))
            check(all(n>=0 for n in spans.values()) and sum(spans.values())==2*spans['overall'],'monotonic sum')
            spans['before_clock']=spans['initial']+spans['materialize_or_mutate']
            rows.append(dict(version=tag,position=int(pos),index=int(prior['index']),op=x[0],n=int(x[1]),revision=int(x[2]),**spans))
    check(len(rows)==228 and len(proc)==8,'coverage')
    return rows,proc
def classify(r):
    if r['op']!='lookup':return 'write'
    if r['n']==0:return 'read_0'
    if r['n']==1:return 'read_1'
    return 'read_2_8' if r['n']<=8 else 'read_9_16'
GROUPS=['lookup','read_0','read_1','read_2_8','read_9_16','write','insert','duplicate','advance']
def select(r,tag):return r['op']==tag or classify(r)==tag
def line(xs):
    data=sorted(xs)
    n=len(xs)
    return dict(samples=n,minimum=data[0],median_twice=data[(n-1)//2]+data[n//2],
                p90_nearest_rank=data[(9*n+9)//10-1],maximum=data[-1],sum_ns=sum(data))
def summaries(rows):
    table=[]
    for tag in GROUPS:
        for version in ('trial','candidate'):
            sel=[r for r in rows if r['version']==version and select(r,tag)]
            for k in FIELDS+['before_clock']:
                table.append(dict(group=tag,version=version,metric=k,**line([r[k] for r in sel])))
    return table
def pairings(rows):
    pairs=[]
    idx={(x['position'],x['index']):x for x in rows}
    for trial,can in [(1,0),(2,3)]:
        for i in range(1,58):
            a,b=idx[trial,i],idx[can,i]
            check(all(a[k]==b[k] for k in ('op','n','revision')),'same position')
            pairs.append(dict(trial=trial,candidate=can,index=i,op=a['op'],n=a['n'],revision=a['revision'],
                              **{k:b[k]-a[k] for k in FIELDS+['before_clock']}))
    totals=[]
    for tag in GROUPS:
        for k in ('before_clock','commit','readback_rows','overall'):
            xs=[p[k] for p in pairs if select(p,tag)]
            totals.append(dict(group=tag,metric=k,lower=sum(v<0 for v in xs),same=xs.count(0),higher=sum(v>0 for v in xs),**line(xs)))
    return pairs,totals
def csv_text(rows):
    b=io.StringIO()
    w=csv.DictWriter(b,fieldnames=list(rows[0]),lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
    return b.getvalue()
def run():
    d=load()
    roots=verify_sources(d)
    rows,procs=check_commands(d)
    pairs,paired=pairings(rows)
    out={'processes.csv':procs,'phases.csv':rows,'summary.csv':summaries(rows),'pair_deltas.csv':pairs,'paired.csv':paired}
    return out,roots
if __name__=='__main__':
    out,roots=run()
    for name,rows in out.items():check(csv_text(rows)==(D/name).read_text(),name)
    print('OK | 4 uninstrumented and 4 instrumented passes | 228 operations | 114 pairs | retained compile failure')
    print(roots)
