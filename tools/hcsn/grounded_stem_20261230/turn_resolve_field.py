"""Complete finite study of the remaining eight one-way edits after the revised template."""
from pathlib import Path
from functools import lru_cache
from hashlib import sha256
import json,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import turn_revise as r
import turn_patch as p
from turn_resolve import adapt
from turn_select import rank,summary
from hia_action import choose


def select(cache):
    data,skipped=r.get(cache)
    source=json.loads((r.HERE/"turn_transaction_selected.json").read_bytes())
    start=source["selected"]
    if start!=247 or source["fixed"]!=231:
        raise ValueError("chain")
    bits=[1<<i for i in range(len(p.NAMES)) if not (start>>i)&1]
    root={k:r.result(rows,start) for k,rows in data.items()}
    adapted={k:[(tuple(adapt(seq)),y,x) for seq,y,x in rows] for k,rows in data.items()}
    def scores(mask,pop):
        return {k:r.result(rows,mask) for k,rows in pop.items()}
    def field(pop):
        table={start+sum(v for i,v in enumerate(bits) if code>>i&1):None for code in range(1<<len(bits))}
        for mask in table:
            if p.mask_for(p.table_for(mask))!=mask:
                raise ValueError("decoder")
            table[mask]=scores(mask,pop)
        if table[start]!=root:
            raise ValueError("structural shift at origin")
        def edges(mask):
            for b in bits:
                if mask&b:
                    continue
                j=mask|b
                gain=rank(table[mask],table[j])
                if gain:
                    yield b.bit_length()-1,gain,j
        @lru_cache(maxsize=None)
        def longest(mask):
            return max((1+longest(j) for _,_,j in edges(mask)),default=0)
        path=[]
        mask=start
        while candidates:=list(edges(mask)):
            values=[[g,len(p.NAMES)-i] for i,g,j in candidates]
            winner,z=choose(values,[len(p.NAMES)+1,1],1,1)
            if winner<0 or z[winner]!=max(z):
                raise ValueError("HIA selection")
            i,g,j=candidates[winner]
            path.append(dict(start=mask,selected=i,after=j,gain=g,summary=summary(table[j])))
            mask=j
        admissible=[m for m in table if rank(root,table[m]) is not None]
        gains=[rank(root,table[m]) for m in admissible]
        h=sha256()
        for m in sorted(table):
            h.update(json.dumps([m,table[m]],sort_keys=True).encode())
        return dict(states=len(table),edges=sum(len(list(edges(m))) for m in table),
            empty=sum(not list(edges(m)) for m in table),longest=max(map(longest,table)),from_start=longest(start),
            path=path,selected=mask,summary=summary(table[mask]),all_on=summary(table[p.FULL]),
            digest=h.hexdigest(),admissible=len(admissible),max_joint_gain=max(gains),
            chosen_gain=rank(root,table[mask]),maximizers=gains.count(max(gains)))
    old=field(data)
    result=field(adapted)
    return dict(start=start,initial=summary(root),omitted=skipped,original=old,adapted=result,
                controls={mode:{k:[v.bit_count() for v in r.result(rows,result["selected"],mode)]
                          for k,rows in adapted.items()} for mode in ("single","recent","never")},
                device_actions=0)


if __name__=="__main__":
    print(json.dumps(select(Path(sys.argv[1])),sort_keys=True))
