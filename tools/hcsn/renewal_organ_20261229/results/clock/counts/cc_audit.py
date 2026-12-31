"""Independent static counting audit. Rules are fixed before examining any new draws."""
from pathlib import Path
import hashlib,json,sys
ROOT=Path(sys.argv[1]).resolve()
sys.path[:0]=[str(Path(__file__).resolve().parent),str(ROOT),str(ROOT.parent)]
PINS={'clock_conditional.py':'ec6f99e0a471a78204740e2c6b83e036d1ff505ccb6e7e1c02d76ca9f3e99554',
      'clock_draw.py':'ff4e0eee65f1f1a941da171476044469041a892edb3374e27f61f6adde75edad',
      'clock_bayes.py':'b45606ce8c3424bf140b767bdd584403b5d03fa8f1e8d5d1752d7ce1a47ba96d',
      'clock_fast.py':'63d89c1f9b814cfd534d372ebf8d8ef00b0e84a9cc85142b067f7e299d7090fd'}
for k,h in PINS.items():
    if hashlib.sha256((ROOT/k).read_bytes()).hexdigest()!=h:raise ValueError('source drift')
import cc_field as ct
from math import comb
from itertools import product

def brute():
    # Exhaust tiny disjoint nonnegative integer histograms, including empty bins and ties.
    cases=0
    for values in product(range(4),repeat=6):
        z=sum(values)
        if not z:continue
        parts=[values[:1],values[1:3],values[3:]]
        for threshold in range(1,7):
            q=sum(min(len(g),6*sum(g)//(threshold*z)) for g in parts)
            hit=sum(sum(6*v>=threshold*z or 6*sum(g)>=threshold*z*len(g) for v in g) for g in parts)
            ct.check(hit<=q<=6//threshold,'tail inequality')
            cases+=1
    return cases

def audit(out):
    sha,ids,ts=ct.rules()
    table={'rule_sha':sha,'sources':PINS,'toy_checks':brute()}
    used=set()
    for n in (32,96):
        rows=[]
        buckets=ct.partition(n)
        for k,bins in enumerate(buckets):
            item=ct.summary(n,k,bins)
            for key,c,s,g in bins:
                i,j,z,mask=key
                ct.check(k==i+j+z+mask.bit_count())
                x,y,w,r=ct.plan(n)
                ct.check(c==comb(x,i)*comb(y,j)*comb(w,z))
            if n==32:
                spend=0
                for key,c,s,g in bins:
                    ident=ct.order32(key)
                    if ident in ids:
                        ct.check(ident not in used)
                        used.add(ident)
                        spend+=c
            else:
                ct.check(ts[k]==item['t'])
                spend=item['charge']
                for row in bins[::137]:
                    ct.check(ct.bulk(n,row[0])==row[1:3])
            ct.check(512*spend<=item['n'],'false admission')
            item['our_charge']=spend
            rows.append(item)
        table[str(n)]=rows
        print(n,len(rows),max(a['our_charge']/a['n'] for a in rows),flush=True)
    ct.check(used==ids)
    table['n_short_codes']=len(used)
    data=(json.dumps(table,sort_keys=True,indent=1)+'\n').encode()
    (out/'cc_audit.json').write_bytes(data)
    print(len(data),hashlib.sha256(data).hexdigest())
if __name__=='__main__':audit(Path(sys.argv[2]))
