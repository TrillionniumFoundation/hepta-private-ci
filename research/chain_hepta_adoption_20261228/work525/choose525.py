"""Lossless piece selection across verified checkpoint subsets, with explicit one-time reference charges."""
from itertools import product
import base64,hashlib,json,sys,zlib
from pathlib import Path

def need(x):
    if not x:raise ValueError('cross-check')

def optimize(rows,fee):
    # In each row (length, reference bit). Zero means independent.
    # The path tuple also supplies deterministic tie breaking by base index.
    active={0:(0,())}
    for row in rows:
        nxt={}
        for prev,(cost,path)in active.items():
            for length,bit in row:
                key=prev|bit
                option=(cost+length,path+(bit.bit_length(),))
                if key not in nxt or option<nxt[key]:nxt[key]=option
        active=nxt
    return min((cost+mask.bit_count()*fee,mask.bit_count(),path,cost,mask)
               for mask,(cost,path)in active.items())

def brute(rows,fee):
    from functools import reduce
    from operator import or_
    outcomes=[]
    for choices in product(*rows):
        total=sum(x[0]for x in choices);mask=reduce(or_,(x[1]for x in choices))
        outcomes.append((total+mask.bit_count()*fee,mask.bit_count(),
                        tuple(x[1].bit_length()for x in choices),total,mask))
    return min(outcomes)

def enumerate_subsets(rows,fee):
    # Independent certificate via all authorized subsets and best local cost.
    return min(sum(min(n for n,b in row if b&~subset==0)for row in rows)
               +fee*subset.bit_count()for subset in range(16))

def test():
    import random
    rand=random.Random(525)
    count=choices=0
    for parts in range(1,6):
        for subset in range(16):
            for fee in (0,1,32,200):
                rows=[]
                for _ in range(parts):
                    row=[(rand.randrange(5,150),0)]
                    for i in range(4):
                        if subset>>i&1 and rand.randrange(3):
                            row.append((rand.randrange(1,150),1<<i))
                    rows.append(row)
                score=optimize(rows,fee)
                need(score==brute(rows,fee)and score[0]==enumerate_subsets(rows,fee))
                count+=1
                import math
                choices+=math.prod(map(len,rows))
    counter=[[(100,0),(70,1),(60,2)],[(100,0),(71,1),(99,2)]]
    need(optimize(counter,20)[0]==161 and sum(min(r)[0]for r in counter)+40==171)
    return [count,choices]

def verify(ref,width):
    old=json.loads(zlib.decompress(base64.b64decode(ref.strip(),validate=True)))
    groups={tuple(g['key']):g for g in old['cases']}
    need(len(groups)==15)
    seeds=[2963,2965,2967];total=width*4
    parts=(total+4095)//4096
    # Layout under study: magic(4), target(32), references(1), pieces(2),
    # packed selector(1), size(2), body digest(32) per piece. Each prior id is 32 bytes.
    table=39+35*parts
    rows=[]
    for seed in seeds:
        records=[groups[seed,seed,step]for step in (0,100,200,300)]
        independent=records[0]['length'][0]
        need(len(independent)==parts)
        for g in records:
            need(g['length'][0]==independent and g['modes'][0]==records[0]['modes'][0])
            need(len(g['length'][1])==len(g['modes'][1])==parts)
            for i,m in enumerate(g['modes'][1]):
                need(m in '01234'and g['length'][1][i]<=independent[i])
                if int(m)<3:need(g['length'][1][i]==independent[i])
        for profile in ('cold','release300','full','striped','three_recent_partial','full_costly'):
            extra=8192 if profile=='full_costly' else 0
            fee=32+extra
            options=[]
            for i,price in enumerate(independent):
                valid={'cold':0,'release300':8,'full':15,'striped':1<<(i%4),
                     'three_recent_partial':14&~(1<<(1+i%3)),'full_costly':15}[profile]
                local=[(price,0)]
                for j,g in enumerate(records):
                    if valid>>j&1 and int(g['modes'][1][i])>=3:
                        local.append((g['length'][1][i],1<<j))
                options.append(local)
            cost,n,assignment,payload,mask=optimize(options,fee)
            need(cost==enumerate_subsets(options,fee))
            same=min(optimize([[(v,b)for v,b in group if b in (0,1<<j)]for group in options],fee)[0]
                     for j in range(4))
            need(cost<=same<=sum(independent))
            mixed=table+payload+32*n
            need(cost+table==mixed+extra*n)
            rows.append(dict(seed=seed,cache=profile,parts=parts,mask=mask,
                assignment=''.join(map(str,assignment)),directory=table+32*n,body=payload,
                encoded=mixed,objective=table+cost,single=table+same,standalone=table+sum(independent),
                gains_vs_single=same-cost,gains_vs_standalone=sum(independent)-cost,fee_per_base=fee))
    groups={}
    for k in sorted(set(row['cache']for row in rows)):
        groups[k]=[sum(row[f]for row in rows if row['cache']==k)for f in
              ('standalone','single','encoded','objective','gains_vs_single','gains_vs_standalone')]
    return dict(rows=rows,groups=groups,receipt=hashlib.sha256(ref.strip()).hexdigest())
def main():
    p=Path(__file__).resolve().parent
    return dict(brute_checks=test(),hcsn=verify((p/'../work501/multi501.b64').read_bytes(),25088),
        gru=verify((p/'../work502/control502.b64').read_bytes(),29312))
if __name__=='__main__':print(json.dumps(main(),separators=(',',':'),sort_keys=True))
