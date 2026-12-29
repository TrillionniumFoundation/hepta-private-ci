"""Offline first-admission inspection and fixed Git tree verification. Never executes Rust."""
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
import difflib
def load():
    raw=(D/'inputs.xz64').read_bytes()
    check(h(raw)=='5a17d022bd640985144332f9f5dad0289a580a1058839196b23e16ac6809bb06','wire')
    d=lzma.LZMADecompressor(memlimit=48*1024**2)
    payload=d.decompress(base64.b64decode(raw.strip(),validate=True),max_length=650000)
    check(d.eof and not d.unused_data and h(payload)=='686c0ecd52ff7b7f431c1da24ed6f384bf605f93e6ce4a2f5dda23744970c853','payload')
    obj=json.loads(payload)
    for tag,name,prior in [('321','operations.csv','3e820d79fe8c511c7cba6c7d9e48d0c4157de0c3e6be857d63c932c595cae211'),
             ('324','phases.csv','d65f56f2b755bd2df9df139deb98023e932f08197321a3a9471a6758ccee4bf1')]:
        check(h(obj[tag].encode())==prior and h(obj[name].encode())+'  '+name in obj[tag],'prior evidence')
    return obj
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
def timings(d):
    profile=list(csv.DictReader(io.StringIO(d['phases.csv'])))
    old={x['index']:x for x in csv.DictReader(io.StringIO(d['operations.csv']))}
    check(len(old)==57 and len(profile)==228,'shape')
    for x in profile:
        a=old[x['index']]
        check((x['op'],x['n'],x['revision'])==(a['op'],a['rows'],a['revision']),'state')
        if a['op']=='lookup':
            n=int(a['rows'])
            check(int(a['clock'])==int(a['changed'])==0 and int(a['eval_trial'])==3*n and
                  int(a['eval_candidate'])==2*n and int(a['post'])==n and int(a['point_post'])==n,'per-read invariant')
    def summary(v,g,p):
        def accept(x):
            if x['version']!=v or (p!='all' and x['position']!=p):return False
            if g in ('1','16'):return x['op']=='lookup' and x['n']==g
            if g=='first':return x['index']=='1'
            return x['op']=='insert' if g=='insert' else x['op']!='lookup'
        rows=[x for x in profile if accept(x)]
        def total(*fields):return sum(int(x[k])for x in rows for k in fields)
        grouped=dict(setup=total('setup'),before_clock=total('before_clock'),clock=total('clock'),
                 validate=total('validate'),commit=total('commit'),readback=total('readback_setup','readback_rows','readback_wait','readback_commit'),
                 finish=total('finish'))
        all_ns=total('overall')
        check(sum(grouped.values())==all_ns>0,'full span')
        grouped['readback_rows']=total('readback_rows')
        return dict(version=v,position=p,group=g,events=len(rows),overall=all_ns,**grouped,
                    **{k+'_pct':f'{n*100/all_ns:.5f}'for k,n in grouped.items()})
    return [summary(v,g,p) for v,positions in [('trial',('all','1','2')),('candidate',('all','0','3'))]
            for p in positions for g in ('1','16','first','insert','write')]
def sources(d):
    check(h(d['test'].encode())=='26990e4cacc1b35092eb41452196c159f33d2f859eb4665a48f8311c83c0a735','fixed test')
    src=d['sources']
    check(set(src)=={'original','new','matched','pruned'},'variants')
    roots={tag:tree(d,leaf) for tag,leaf in src.items()}
    check(roots['original']==CANDIDATE and roots['new']=='200dd0eb089b6b35b821a7e4fdbbc0ae620c6117','fixed')
    probes=[]
    for label,base in [('matched','original'),('pruned','new')]:
        body,tail=src[label].split('\n#[cfg(all(test, unix))]\nmod sql331 {')
        p=r"(?m)^([ ]*)#\[cfg\(all\(test, unix\)\)\]\n\1((?:sql331::|if revision == 0 \{ sql331::|let base331 = ).*?)\n"
        check(re.sub(p,'',body)==src[base],'identical except markers')
        tags=[m[1] for m in re.findall(p,body)]
        check(len(tags)==(7 if label=='matched' else 8),'marker count')
        probes.append(([t for t in tags if 'if revision == 0 'not in t],tail))
    check(probes[0]==probes[1],'same probes')
    x=src['original']
    y=src['new']
    check(y.count('SELECT NOT EXISTS(SELECT 1 FROM discovery_providers_v1)')==1,'empty')
    check('let empty = revision == 0' in y and 'let prior = if empty {'in y and 'let counts = if empty {' in y,'guard')
    check(x.split('            check_deadline(deadline)?;\n            let prior =')[0]==
          y.split('            check_deadline(deadline)?;\n            // Revision zero')[0],'prefix')
    check(x.split('                    counts.0 < MAX_IDENTITIES')[1]==y.split('                    counts.0 < MAX_IDENTITIES')[1],'remaining transaction')
    for name in ('new','matched','pruned'):
        row='variant '+name+' '+roots[name]+' '+oid(b'blob',src[name].encode())+' '+h(src[name].encode())
        check(d['main'].count(row)==1,'variant')
        [record]=[a.split()for a in d['main'] if a.startswith('program '+name+' ')]
        check(record[2:]==[roots[name],d['images']['records-'+name],'1011',
             '5dd991437efd717cff7acad3a2c5a6c00c8fbb24d2149892c61c559991316f42'],'roster')
    check(len(d['prep_failures'])==4 and len({a for a in d['main'] if a.startswith('sparse ')})==8,'sparse')
    delta=''.join(difflib.unified_diff(x.splitlines(True),y.splitlines(True),fromfile='a/'+DB,tofile='b/'+DB))
    check((D/'private.patch').read_text()==delta,'diff')
    return roots

def commands(d):
    order=['new-dev','new-rustfmt','new-staged','new-format','new-build','new-multi','new-first','new-follow','new-clippy']
    for group in ('matched','pruned'):
        order.extend(group+'-'+v for v in ('dev','staged','build','multi','first','follow'))
    check([r['log']for r in d['commands']]==[k+'.log'for k in order],'order')
    tests={'multi':SELECTOR,
        'first':'cell::discovery::directory::first_publication_rebinds_reads_and_reopens_without_metadata_writes',
        'follow':'cell::discovery::directory::client_read_tests::same_request_reads_reuse_only_the_confirmed_second_and_revision'}
    traces={}
    for c,key in zip(d['commands'],order):
        group,case=key.split('-')
        text=c['masked']
        check(h(text.encode())==c['masked_sha256'] and c['rc']==0,'command')
        if '<work>'not in text and '<HOME>'not in text:check(h(text.encode())==c['sha256'],'raw')
        cmd=c['cmd']
        if case in tests:
            check(cmd==['<work>/records-'+group,tests[case],'--exact','--test-threads=1','--nocapture'],'selector')
            check('test '+tests[case]+' ...' in text and
                  'test result: ok. 1 passed; 0 failed; 0 ignored; 0 measured; 1010 filtered out;'in text,'test result')
            markers=[ln.partition('DIR331 ')[2].split()for ln in text.splitlines()if 'DIR331 'in ln]
            check(len(markers)==(0 if group=='new' else 19 if case=='multi' else 3),'actual n')
            traces[group,case]=markers
        elif case in ('dev','staged'):
            check(cmd==['bash','scripts/project-preflight.sh','--'+case] and json.loads(text)['result']=='PASS','preflight')
        elif case in ('build','clippy'):
            args=['--locked','--offline','--manifest-path','trillionnium/Cargo.toml','-p','trnm-data-availability','--all-features','--lib']
            expected=['cargo','test',*args,'-j','1','--no-run'] if case=='build' else ['cargo','clippy',*args,'--tests','-j','1','--','-D','warnings']
            check(cmd==expected,'compile')
        elif case=='format':
            check(cmd==['cargo','fmt','--manifest-path','trillionnium/Cargo.toml','-p','trnm-data-availability','--','--check'],'format')
        else:check(cmd==['rustfmt','--edition','2021','--config','skip_children=true',DB],'rustfmt')
    return traces
def compare(d,traces):
    counters=[x for x in csv.DictReader(io.StringIO(d['operations.csv'])) if x['op']!='lookup']
    multi=[(x['op'],int(x['revision'])-1,int(x['changed']))for x in counters]
    expected={'multi':multi, 'first':[('insert',0,2),('insert',1,2),('advance',2,2)],
              'follow':[('insert',1,2),('duplicate',2,1),('advance',3,2)]}
    rows=[]
    for name,sched in expected.items():
        for i,(a,b,(op,prior,delta)) in enumerate(zip(traces['matched',name],traces['pruned',name],sched),1):
            check(a[:3]==b[:3]==[str(prior),str(prior+1),str(delta)],'real changes')
            old='MP'+('K' if op=='insert' else '')+'CPMTMP'
            new=old if prior else 'MECPMTMP'
            check(a[3]==old and b[3]==new,'measured sequence')
            reads=lambda s:sum(s.count(c)for c in 'PEK')
            rows.append(dict(fixture=name,index=i,op=op,previous=prior,updated=prior+1,
                             changed=delta,original=a[3],candidate=b[3],
                             original_relevant_sql=reads(a[3]),candidate_relevant_sql=reads(b[3]),
                             original_before_insert=reads(a[3].split('C')[0]),
                             candidate_before_insert=reads(b[3].split('C')[0]),
                             saved=reads(a[3])-reads(b[3])))
    check(len(rows)==25 and sum(x['saved']for x in rows)==2 and sum(x['changed']for x in rows)==48,'coverage')
    return rows

def render(rows):
    buf=io.StringIO()
    w=csv.DictWriter(buf,fieldnames=list(rows[0]),lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue()
def run():
    d=load()
    roots=sources(d)
    rows=compare(d,commands(d))
    return {'proportions.csv':render(timings(d)),'receipts.csv':render(rows)},roots
if __name__=='__main__':
    tables,roots=run()
    for k,v in tables.items():check((D/k).read_text()==v,k)
    print('OK | 228 historical operations | 9 exact tests | 25 paired admissions | 2 statements saved')
    print(roots)
