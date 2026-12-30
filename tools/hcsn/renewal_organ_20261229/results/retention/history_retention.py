"""Streaming identity and length audit of outer Git objects. No archive execution."""
from pathlib import Path
import hashlib,json,argparse,re,collections
SERIES=[["constraint",9182,9658],["calls",9808,9810],["outputs",9812,9832]]
ROWS=json.loads('''[["P9182",334136,"a861063c44ff968371e9105d6af8b8abb80da857b479c6b23b4a8276357b879f"],["P9588",20376,"0155d26143c4eb4fbbfa131c3a69fb92934b6dc70989b7da6f7bfa2d593a6356"],["P9593",55520,"5241ea56852ef3d46e7fa6ad9621231cc14308c73988caf888b922e4af12aa7e"],["P9594",581183,"5ff81dbed7f68f55b0278205a5ead71e3e2590061af1a3bf7091dcf51b1f011f"],["P9595",2479,"1096fc942a943ccf5738e5cf1c5ee7a718d1c41c35eca054da8e510fed94b305"],["P9656",850524,"fb59a7aa13244c79c9b1281063090a52ff76f00eeae32cf9681a122eaca5d113"],["P9657",48659,"11a0b668fe0eb238353d7ee5ff63da0befde31ac6cac455f4151ee27fa9a1fee"],["P9658",217106,"91a0b7cffa473946d26e1d4d97df46e1988d18a544df6c2ccaf1d269aaccdc0f"],["P9808",663654,"ebce456bef6aa6d128b8f23a0ce701ea3986e73e05ed69484465fad7cfc93c9c"],["P9809",105109,"d4b16afe532ed10fdfbb2350fc71f611d92dd7e510aa5815c4dfdbaf4340b8ac"],["P9810",1851145,"4863296254ac235b5baccccfb04aacdd10f689da6bb34e44e2e5f97a735e92d9"],["P9812",103430,"892dac00479dd57a2b81d4720e248d512003782e281abcf6ea49282b5ddb2de5"],["P9814",79785,"db893eeae49242d34ca4450a91be57ef317928a7ac45c26fda495f8b5f98f8c8"],["P9815",12263,"ac26e2604b827a3783492426ba2dd4f948cdcfd015c05de275db4888caa3070f"],["P9817",1344,"6ac0bc4e8f6ef9d5f3a5baca8c0f447f4018be1b253971505d6bb25a3025b0c8"],["P9818",22126,"1346140d99a4ad6cdada3e3effe96c4126ff791754c393baa6ea311a3d7e2ec0"],["P9819",3635,"a0efc8c4e77c74b94057c4775ce3e617a8a0ea66b108e91abe47cd3e5ff089a0"],["P9820",3525,"0d7a13204f7be2e9d2d8d0321e292ba3caeaba725e95d52fa01e63b0ea8f9689"],["P9821",30806,"583c436e9cac2b670facb739bf890399fb4a33ac897c890fc83f7bec1345d948"],["P9823",2580,"59b05eccc011f8088f17b45ccaf715b540470107fd8702ad9a1ead5e35362ea1"],["P9825",736280,"761b22a9068a5e9915abc15f74238ca74db0209d2ea900014ea72b73e9c210cc"],["P9826",481547,"e26120e70b23f6f3476e0ee063505863ae0b35d14c4903a2eab6c7146a6f52c9"],["P9828",2957,"474dc0e9fee0c3a48886c0cca3eda28419d46c93392c82f37ff7b7c8e31dfcad"],["P9829",2746,"f01c4ce64701d749916f8309cd9d5d79dc0154e49c96bd1be8ebad19c7570fa2"],["P9830",126312,"1d36654f1824bb958ed4d00b5e349b7b3a639a497cc65f18430ada4e44074a73"],["P9831",7642,"6e6c9b7aa5ef05e8ed94a8a50357d40158b87760a5513755bf4dac18fc7db881"],["P9832",130690,"26aaec9640ec84c8fa731c3a4d0488d82ab2dce265333561135f8ad79487fa31"]]''')
FINGERPRINT='ad9f2d0cfd127f09abcce4cc3dddc6f449f4b2b1aa154f47c347776e6f0e3592'
def check(value):
    if not value:raise ValueError('integrity or coverage')
def replay(ids,root,recorded):
    h=hashlib.sha256(json.dumps(ROWS,separators=(',',':')).encode())
    check(h.hexdigest()==FINGERPRINT)
    check(len(ROWS)==len(ids)==len(set(ids.values()))and set(ids)=={r[0]for r in ROWS})
    totals={}
    for key,n,digest in ROWS:
        oid=ids[key]
        check(re.fullmatch('[a-f0-9]{40}',oid)and re.fullmatch('[a-f0-9]{64}',digest))
        check(0<=n<=6*1024*1024)
        if not recorded:
            f=root/oid
            check(not f.is_symlink()and f.is_file()and f.stat().st_size==n)
            content=hashlib.sha1(b'blob '+str(n).encode()+b'\0')
            checksum=hashlib.sha256()
            with f.open('rb')as src:
                while chunk:=src.read(65536):
                    content.update(chunk);checksum.update(chunk)
            check(content.hexdigest()==oid and checksum.hexdigest()==digest)
        part=[row[0]for row in SERIES if row[1]<=int(key[1:])<=row[2]]
        check(len(part)==1)
        t=totals.setdefault(part[0],dict(count=0,bytes=0))
        t['count']+=1;t['bytes']+=n
    return dict(group=totals,identities=len(ROWS),bytes=sum(r[1]for r in ROWS),
        check_mode='receipt_only'if recorded else 'local_bytes',manifest_sha256=FINGERPRINT,
        payload_sha256_unique=len({r[2]for r in ROWS}),full_archive_decompression=False)

import zlib
def record(ids,root,k):
    oid=ids['P'+str(k)];f=root/oid
    check(not f.is_symlink() and f.is_file() and f.stat().st_size<=6*1024*1024)
    b=f.read_bytes()
    check(hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==oid)
    de=zlib.decompressobj(wbits=31);raw=de.decompress(b,32*1024*1024)
    check(de.eof and not de.unused_data and not de.unconsumed_tail)
    return [json.loads(x)for x in raw.splitlines()]if k>=9821 else json.loads(raw)

def joined(ids,root):
    written=record(ids,root,9182)
    strict=record(ids,root,9832)
    key=lambda r:tuple(r[x]for x in ('group','level','protected','seed','k','shots'))
    a={key(r):r for r in written['records']};b={key(r):r for r in strict}
    check(len(a)==len(b)==len(strict)==len(written['records'])==324 and set(a)==set(b))
    tabs={};strata={};bounds={}
    for g,left in a.items():
        right=b[g]
        check(all(left['before'][panel]['hits']==right['before'][panel]['hits']for panel in ('query','older')))
        check(left['query_n']==right['before']['query']['n']and left['older_n']==right['before']['older']['n'])
        views={'before':right['before']}
        views.update({k:v for k,v in left['editors'].items()})
        for k,v in right['heads'].items():
            check(v['status']=='passed');views[k]=v['panels']
        for k,v in views.items():
            checked=k in left['editors']
            table=tabs.setdefault(k,dict(groups=0,q_n=0,q_hits=0,o_n=0,o_hits=0,q_losses=0,o_losses=0,q_up_o_down=0,
                   worst_q=0,worst_o=0,non_simplex_query=0 if checked else None))
            qd=v['query']['hits']-views['before']['query']['hits'];od=v['older']['hits']-views['before']['older']['hits']
            if k!='before':
                tag=k+'_'+str(left['protected'])
                cell=bounds.setdefault(tag,dict(query_delta=0,older_delta=0,older_declines=0,queries=0,older=0,
                        losses_lower=0,losses_upper=0,losses_upper_even_without_declines=0))
                n=left['older_n'];pre=views['before']['older']['hits'];post=v['older']['hits']
                check(0<=pre<=n and 0<=post<=n)
                lo=max(0,pre-post);hi=min(pre,n-post)
                cell['losses_lower']+=lo;cell['losses_upper']+=hi
                cell['queries']+=left['query_n'];cell['older']+=n
                cell['older_declines']+=int(od<0);cell['query_delta']+=qd;cell['older_delta']+=od
                if od>=0:cell['losses_upper_even_without_declines']+=hi
            table['groups']+=1;table['q_n']+=left['query_n'];table['q_hits']+=v['query']['hits']
            table['o_n']+=left['older_n'];table['o_hits']+=v['older']['hits']
            table['q_losses']+=int(qd<0);table['o_losses']+=int(od<0)
            table['q_up_o_down']+=int(qd>0 and od<0)
            table['worst_q']=min(table['worst_q'],qd);table['worst_o']=min(table['worst_o'],od)
            if checked:
                table['non_simplex_query']+=int(v['query']['simplex_violation']>1.e-6)
        group=left['level']+'_'+str(left['protected'])
        stat=strata.setdefault(group,dict(rows=0,query=0,older=0,nll_query=0.,nll_older=0.,query_wins=0,older_wins=0))
        stat['rows']+=1
        for panel in ('query','older'):
            s=views['strict_output'][panel];t=views['target_only'][panel]
            n=views['before'][panel]['n'];check(s['n']==t['n']==n)
            stat[panel]+=s['hits']-t['hits'];stat[panel+'_wins']+=int(s['hits']>t['hits'])
            stat['nll_'+panel]+=n*(s['mean_nll']-t['mean_nll'])
    check(len(strata)==12 and all(row['rows']==27 for row in strata.values()))
    # Confirm original summary on editor outputs; no interpretation of the request labels.
    check(len(written['summary'])==36)
    for row in written['summary']:
        v=[r for r in a.values()if r['level']==row['level'] and r['protected']==row['protected']]
        check(len(v)==row['groups'] and sum(x['query_n']for x in v)==row['query_exposures'])
        check(sum(x['editors'][row['method']]['query']['hits']for x in v)==row['query_hits'])
    subset=record(ids,root,9821);check(len(subset)==12)
    correct=collections.Counter()
    for row in subset:
        for k,v in row['methods'].items():
            for panel in ('query','older'):
                if k!='proper_logit':
                    check(v['evaluation'][panel]['hits']==b[key(row)]['heads'][k]['panels'][panel]['hits'])
                correct[k+'_'+panel]+=v['evaluation'][panel]['hits']
    return dict(totals=tabs,older_retention=bounds,strict_minus_target=strata,distinct_query_digests=len(set(x['query_digest']for x in a.values())),
                 duplicate_subset_12=dict(correct))

def matrix(ids,root):
    out={}
    for k in (9825,9826):
        rows=record(ids,root,k)
        for row in rows:
            check(row['exit_code']==0 and not row['timed_out'])
            z=row['result'];audit=z['audit']
            part=z['method']+'_'+str(z['protected'])
            t=out.setdefault(part,dict(rows=0,converged=0,quality_rows=0,query_gain=0,older_gain=0,
                 q_gain_o_loss=0,reverse_autodiff_declared=0,reverse_autodiff_used=0))
            t['rows']+=1;t['converged']+=int(audit['converged'])
            t['reverse_autodiff_declared']+=int('reverse_autodiff'in audit)
            t['reverse_autodiff_used']+=int(bool(audit.get('reverse_autodiff',False)))
            if z.get('quality'):
                u=z['quality'];v=z['before']
                dq=u['query']['hits']-v['query']['hits'];do=u['older']['hits']-v['older']['hits']
                t['quality_rows']+=1;t['query_gain']+=dq;t['older_gain']+=do
                t['q_gain_o_loss']+=int(dq>0 and do<0)
    return out

def calls(ids,root):
    ans={}
    for k in (9808,9809):
        rows=record(ids,root,k)
        check(len(rows['calls'])==(sum(rows['counts'].values())if 'counts'in rows else rows['count']))
        by=collections.defaultdict(set)
        for r in rows['calls']:
            check(type(r['status'])is int)
            for x in ('input_sha256','output_sha256'):check(re.fullmatch('[a-f0-9]{64}',r[x]))
            key=tuple(r.get(a)for a in ('kernel','channels','weights_sha256','atoms','rules','rounds','input_sha256'))
            by[key].add(r['output_sha256'])
        ans[str(k)]=dict(rows=len(rows['calls']),status_histogram=dict(collections.Counter(str(r['status'])for r in rows['calls'])),observed_keys=len(by),multiple_outputs=sum(len(v)>1 for v in by.values()))
    return ans
def extra_report(ids,root):
    return dict(joined=joined(ids,root),solver_summary=matrix(ids,root),archived_calls=calls(ids,root))

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('index',type=Path);p.add_argument('cache',type=Path)
    p.add_argument('--receipt',action='store_true')
    a=p.parse_args();ids=json.loads(a.index.read_text())
    out=replay(ids,a.cache,a.receipt)
    out.update(extra_report(ids,a.cache))
    print(json.dumps(out,sort_keys=True,indent=1))
