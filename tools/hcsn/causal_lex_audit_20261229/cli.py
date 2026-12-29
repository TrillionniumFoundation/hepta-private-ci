"""Exercise runtime.py via the public flags. Generate all inputs in a temporary directory."""
from numeric import *
import argparse
from bisect import bisect_right
from tempfile import TemporaryDirectory
import subprocess
import math


def call(folder,size,args,valid=True):
    program=[sys.executable,'-B',str(LEX/'runtime.py'),str(folder),size,*map(str,args)]
    result=subprocess.run(program,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    if valid:
        must(result.returncode==0,'command status')
        d=json.loads(result.stdout)
        must(d['size']==size and d['authority']=='DENY_ALL' and d['external_actions']==0,'report')
        return d
    must(result.returncode!=0 and not result.stdout.strip(),'invalid command')


def compare(folder,size,args):
    x=call(folder,size,args)
    y=call(folder,size,args+['--hia'])
    n=y.pop('hia_calls')
    must(x.pop('hia_calls')==0 and n>0 and x==y,'command parity')
    return x,n


def independent(f,a,sources,context):
    history=sources+[context]
    base=a[int(f.encode(context)[-1])]
    p=base
    for k,g in enumerate([256,64,8,4,2],1):
        if k>len(context):
            break
        suffix=context[-k:]
        c=Counter(raw[j] for raw in history for j in range(k,len(raw)) if raw[j-k:j]==suffix)
        p=oracle(p,c,g)
    return base,p


def score(f,a,support,query):
    frozen=edited=0.
    hits=base_hits=0
    for i,y in enumerate(query[1:],1):
        prior,pred=independent(f,a,[support],query[:i])
        for offset,p in enumerate((prior,pred)):
            weights=[int(v)-(int(p[j-1]) if j else 0) for j,v in enumerate(p)]
            hit=weights.index(max(weights))==y
            term=-math.log(weights[y]/Q)
            if offset:
                hits+=int(hit)
                edited+=term
            else:
                base_hits+=int(hit)
                frozen+=term
    return dict(targets=len(query)-1,frozen_nll=frozen/(len(query)-1),edited_nll=edited/(len(query)-1),
                top1=hits,frozen_top1=base_hits)


def run(folder):
    profile={}
    support=(b'Archive A\n'*7)[:64]
    query=(b'Archive B\nArchive A\n'*6)[:111]
    prompt='Archive A'
    seed=1279
    with TemporaryDirectory() as tmp:
        path=Path(tmp)
        a=path/'source'
        b=path/'test'
        a.write_bytes(support)
        b.write_bytes(query)
        for size in rt.SIZES:
            f,table=rt.load_table(folder,size)
            x,m=compare(folder,size,['--support',a,'--query',b])
            check=score(f,table,support,query)
            must(all(x[k]==v for k,v in check.items()),'separate score')
            y,n=compare(folder,size,['--support',a,'--prompt',prompt,'--steps',64,'--seed',seed])
            rng=np.random.default_rng(seed)
            seq=prompt.encode()
            for _ in range(64):
                _,p=independent(f,table,[support],seq)
                draw=int(rng.integers(Q))
                seq+=bytes([bisect_right(p.tolist(),draw)])
            raw=seq[len(prompt):]
            must(y['sample_hex']==raw.hex() and y['text']==raw.decode(errors='replace') and
                 y['valid_utf8']==(y['text'].encode()==raw),'independent generation')
            profile[size]=dict(query=x,query_calls=m,generation_calls=n,sample_digest=digest(raw))
        # All files below are synthetic. Test total support+query budget exactly.
        size=rt.SIZES[0]
        a.write_bytes(bytes(4092))
        b.write_bytes(bytes(5)+bytes([147]))
        extreme,calls=compare(folder,size,['--support',a,'--query',b])
        # Longest permitted prompt and continuation, also at the total budget.
        a.write_bytes(b'a'*1794)
        longgen,longcalls=compare(folder,size,['--support',a,'--prompt','a'*2048,'--steps',256,'--seed',seed])
        must(len(longgen['sample_hex'])==512,'maximum generation length')
        b.write_bytes(bytes(4097))
        longscore,scorecalls=compare(folder,size,['--query',b])
        must(longscore['targets']==4096,'maximum query length')
        a.write_bytes(bytes(4092))
        b.write_bytes(bytes(7))
        invalid=[['--support',a,'--query',b],['--steps',0],['--steps',257],['--prompt',''],
                 ['--prompt','.'*2049]]
        for args in invalid:
            call(folder,size,args+['--hia'],False)
        b.write_bytes(b'x')
        call(folder,size,['--query',b,'--hia'],False)
        a.write_bytes(bytes(4098))
        call(folder,size,['--support',a,'--hia'],False)
    return dict(profiles=profile,extreme=extreme,extreme_calls=calls,invalid=len(invalid)+2,
                full_prompt_calls=longcalls,full_query_calls=scorecalls,
                full_prompt_digest=digest(bytes.fromhex(longgen['sample_hex'])))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('tables',type=Path)
    p.add_argument('--out',type=Path)
    opts=p.parse_args()
    result=run(opts.tables)
    if opts.out:
        with opts.out.open('x') as f:
            json.dump(result,f,indent=2)
    print(result)
