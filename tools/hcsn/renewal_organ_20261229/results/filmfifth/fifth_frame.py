"""Outer-panel metadata only. No test-question or label access, no live
archive ranges in this module. The roster and rank record remain private.
"""
from pathlib import Path
from math import comb
from fractions import Fraction
import os,sys,struct,json
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
for k in ('METAPILOT_HOME','META_THIRD_HOME','META_FOURTH_HOME'):
    if k in os.environ:sys.path.insert(0,os.environ[k])
import fourth_sample as fourth
import pilot_source as ar
from observer_audit import sha,pin,need,reproduce,CATS
from fifth_draw import unrank,draw_bound,FULL,SIZE
FOURTH='bff50fe13dd7856b744ab55e45bc16641b975914c7f3a061919205790abb76bb'
RECEIPT='e3f020ed6f8a82ba6748ea1955dd5ea1e0cb1cbb9809a36db02de2f108af9534'
def banks(meta,prev,third,four):
    pin(Path(fourth.__file__),FOURTH)
    prior=reproduce(meta,prev,third/'owner',third/'third_blind')[0]
    newest=fourth.table(meta,prev,third,four/'owner')
    receipt=json.loads(pin(four/'owner/receipt_fourth.json',RECEIPT))
    need(receipt['order_commitment']==newest[0]['order_commitment'])
    prior.append(newest[1])
    used=set().union(*map(set,prior))
    need(len(used)==1824 and all(sum(i==h for i,j in used)==608 for h in (1,2,3)))
    cat=json.loads(pin(meta,CATS))
    src={}
    saved=ar.section
    def offline(*args):raise ValueError('cached directory required')
    ar.section=offline
    try:
        for h,n in enumerate(ar.TEST,1):
            obj=cat[f'{h}-hop/audio/qa_test.npz']
            roster=ar.central(obj,'test',n,[])
            footer=ar.readspan(obj,obj['size']-65536,65536,[])
            eocd=footer.rfind(b'PK\x05\x06');need(eocd>=0)
            last=struct.unpack_from('<I',footer,eocd+16)[0]
            cursor=0;remaining=[]
            for j in sorted(roster,key=lambda j:roster[j][0]):
                offset,cz,sz,crc,code,name=roster[j]
                need(offset==cursor)
                cursor=offset+30+len(name)+cz
                if (h,j)not in used:remaining.append((j,offset,cursor,roster[j]))
            need(cursor==last and len(remaining)==n-608)
            src[h]=remaining
    finally:ar.section=saved
    return src,cat
def inventory(source):
    stats={};size=requests=Fraction(0);upper=0
    for h,eligible in source.items():
        n=len(eligible);p=Fraction(512,n)
        gaps=sum(row[2]!=eligible[(j+1)%n][1]for j,row in enumerate(eligible))
        lengths=[z-a for _,a,z,_ in eligible]
        max_block=sum(sorted(lengths)[-16:]);need(max_block<=2_000_000)
        ref=32+gaps*Fraction(480,n)
        size+=p*sum(lengths);requests+=ref;upper+=gaps+32
        stats[h]=dict(available=n,groups=n//16,unused_per_rotation=n%16,cyclic_breaks=gaps,
            max_segment_upper_bytes=max_block,expected_bytes=float(p*sum(lengths)),
            expected_requests=float(ref),requests_upper=32+gaps,inclusion=[512,n])
    return dict(program=sha(Path(__file__).read_bytes()),available=sum(map(len,source.values())),by_hop=stats,
           expected_bytes=float(size),expected_requests=float(requests),requests_upper=upper,
           rows=1536,excluded_prior=1824,selected_blocks=96)
def bounds(source):
    choices=[]
    for h in (1,2,3):
        n=len(source[h]);choices.extend((n,comb(n//16,32)))
    return choices+list(range(FULL,1,-1))
def arrange(source,tape):
    all_bounds=bounds(source)
    need(len(tape)==len(all_bounds)and all(type(x)is int and 0<=x<m for x,m in zip(tape,all_bounds,strict=True)))
    work=[];roster=[];buf=iter(tape)
    for h in (1,2,3):
        members=source[h];n=len(members)
        rotation=next(buf)
        for b in unrank(n//16,32,next(buf)):
            local=[]
            for i in range(16):
                j,a,z,entry=members[(rotation+b*16+i)%n]
                roster.append((h,j))
                if local and local[-1][2]==a:
                    local[-1][2]=z;local[-1][3].append((j,entry))
                else:local.append([h,a,z,[(j,entry)]])
            work.extend(local)
    need(len(roster)==len(set(roster))==FULL)
    for end in range(FULL-1,0,-1):
        i=next(buf)
        roster[end],roster[i]=roster[i],roster[end]
    need(all(0<b-a<=2_000_000 for _,a,b,_ in work))
    return roster,work
if __name__=='__main__':
    os.umask(0o077);need(len(sys.argv)==5)
    print(json.dumps(inventory(banks(*map(Path,sys.argv[1:]))[0]),sort_keys=True,indent=2))
