"""Offline counter arithmetic and fixed Git tree verification. Never executes Rust."""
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
    b=(D/'input.xz64').read_bytes()
    check(h(b)=='4be9d868485fcf267547b8b0ab299425fde7dfcd98d3557baaa867c5b5134061','archive')
    de=lzma.LZMADecompressor(memlimit=48*1024**2)
    buf=de.decompress(base64.b64decode(b.strip(),validate=True),max_length=180000)
    check(de.eof and not de.unused_data and h(buf)=='f97ee4a6248a9daa7e27f8524328c935e4a7468e407bc9f8b751f2af19a650b3','payload')
    d=json.loads(buf)
    check(h(json.dumps(d['records'],sort_keys=True).encode())==d['seal'],'observations')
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
def sources(d):
    expected={}
    probes=[]
    check(d['records']['test_sha']==h(d['test'].encode())=='26990e4cacc1b35092eb41452196c159f33d2f859eb4665a48f8311c83c0a735','test')
    for tag,base in [('trial',TRIAL),('candidate',CANDIDATE)]:
        src=d[tag]
        split='\n#[cfg(all(test, unix))]\nmod operation_counts {'
        body,tail=src.split(split)
        patt=r'(?m)^([ ]*)#\[cfg\(all\(test, unix\)\)\]\n\1(operation_counts::[^\n]+;)\n'
        points=[x[1] for x in re.findall(patt,body)]
        check(len(points)==14,'test-only probes')
        probes.append((points,tail))
        clean=re.sub(patt,'',body)
        check(tree(d,clean)==base,'remove instrumentation '+tag)
        expected[tag]=tree(d,src)
        label='instrumented '+tag+' '+expected[tag]+' '+oid(b'blob',src.encode())+' '+h(src.encode())+' '+d['records']['test_sha']
        check(d['main'].count(label)==1,'source hash')
    check(probes[0]==probes[1],'different probes')
    check(expected['candidate']==d['records']['terminal'],'final tree')
    check(h(d['candidate'].encode())==d['records']['implementation_sha'],'final file')
    rosters={}
    for name in ('trial','candidate'):
        [fields]=[ln.split() for ln in d['main'] if ln.startswith('roster '+name+' ')]
        check(fields[2]=='1011' and fields[4]==d['records']['images'][name],'image')
        rosters[name]=fields[3]
    check(rosters['candidate']==rosters['trial'],'same roster')
    check(d['main'][-1].split()==['terminal',expected['candidate'],expected['trial'],
              d['records']['images']['candidate'],d['records']['images']['trial']],'terminal')
    return expected
def observations(d):
    order=['candidate-preflight','candidate-staged','candidate-build','candidate-first','return-preflight',
           'trial-preflight','trial-staged','trial-build','trial-first','trial-repeat','redraw-preflight','candidate-repeat']
    items=d['records']['calls']
    check([x['log'] for x in items]==[k+'.log' for k in order],'order')
    evidence={}
    for k,c in zip(order,items):
        body=c['masked']
        check(c['rc']==0 and c['masked_sha256']==h(body.encode()),'log')
        if '<work>' not in body and '<HOME>' not in body:check(c['sha256']==h(body.encode()),'raw')
        if k.endswith(('-first','-repeat')):
            a=k.split('-')[0]
            check(c['cmd']==['<work>/records-'+a,SELECTOR,'--exact','--test-threads=1','--nocapture'],'selector')
            check('test result: ok. 1 passed; 0 failed; 0 ignored; 0 measured; 1010 filtered out;' in body,'result')
            check('test '+SELECTOR+' ...' in body,'fixture')
            rows=[]
            for line in body.splitlines():
                if 'DIR321 ' not in line:continue
                cells=line.partition('DIR321 ')[2].split()
                check(len(cells)==15,'columns')
                rows.append([cells[0]]+list(map(int,cells[1:])))
            check(len(rows)==57,'row count')
            evidence[k]=rows
        elif k.endswith('-build'):
            check(c['cmd']==['cargo','test','--locked','--offline','--manifest-path','trillionnium/Cargo.toml',
                  '-p','trnm-data-availability','--all-features','--lib','-j','1','--no-run'],'build')
        else:
            mode='--dev' if k.endswith('-preflight') else '--staged'
            check(c['cmd']==['bash','scripts/project-preflight.sh',mode] and json.loads(body)['result']=='PASS','preflight')
    for tag in ('candidate','trial'):
        check(evidence[tag+'-first']==evidence[tag+'-repeat'],'repeat '+tag)
    return evidence['trial-first'],evidence['candidate-first']
def compare(a,b):
    schedule=[('insert',1),('lookup',0)]
    for n in range(1,17):schedule.extend([('insert',1),('lookup',1),('lookup',n)])
    schedule.extend([('duplicate',1),('lookup',16),('advance',1),('lookup',16),('lookup',1),('lookup',16),('lookup',1)])
    check(len(a)==len(b)==len(schedule),'aligned lengths')
    revision=0
    changes=1 # initial singleton insert before this fixture
    rows=[]
    for i,(old,new,(op,n)) in enumerate(zip(a,b,schedule),1):
        if i==56:changes=0 # local file closed and reopened
        check(old[:2]==[op,n] and old[:6]==new[:6] and old[7:]==new[7:],'alignment')
        delta={'lookup':0,'insert':2,'duplicate':1,'advance':2}[op]
        revision+=int(op!='lookup')
        check(old[2:6]==[revision,changes,changes+delta,int(op!='lookup')],'writes')
        changes=old[4]
        if op=='lookup':
            check(old[6:9]==[2*n,0,n] and new[6:9]==[n,0,n],'read evaluation')
            check(old[9:]==[n,0,n,1,0,1],'fresh point reads')
        else:
            hit=int(op!='insert')
            check(old[6:9]==[2*hit,1,1] and new[6:9]==[hit,1,1],'write evaluation')
            check(old[9:]==[1,1,1,0,0,0],'write reads')
        rows.append(dict(index=i,op=op,rows=n,revision=revision,changes_before=old[3],changes_after=old[4],
                  changed=delta,clock=old[5],first_trial=old[6],first_candidate=new[6],in_tx=old[7],post=old[8],
                  eval_trial=sum(old[6:9]),eval_candidate=sum(new[6:9]),saved=old[6]-new[6],
                  point_first=old[9],point_in_tx=old[10],point_post=old[11],owners_first=old[12],
                  owners_in_tx=old[13],owners_post=old[14]))
    return rows
def summary(rows):
    table=[]
    for label in ('lookup','insert','duplicate','advance','all'):
        sample=[r for r in rows if label=='all' or r['op']==label]
        table.append(dict(op=label,count=len(sample),**{k:sum(r[k] for r in sample)for k in rows[0]
             if k not in ('op','index','revision','changes_before','changes_after')}))
    r=table[-1]
    check((r['eval_trial'],r['eval_candidate'],r['changed'],r['clock'],r['post'])==(648,444,37,19,221),'overall')
    return table
def render(rows):
    f=io.StringIO()
    w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
    return f.getvalue()
def run():
    d=load()
    roots=sources(d)
    rows=compare(*observations(d))
    return {'operations.csv':render(rows),'totals.csv':render(summary(rows))},roots
if __name__=='__main__':
    tables,trees=run()
    for k,v in tables.items():check(v==(D/k).read_text(),k)
    print('OK',trees,'four single-test runs, 57 operations per run')
