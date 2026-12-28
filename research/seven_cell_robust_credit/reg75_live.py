"""Real stdin regression for synthetic signed test tasks. Each row starts a new process."""
from hashlib import file_digest
import os
from pathlib import Path
import sys
from lineage_source import check,wire
from reg72_contract import Q,check_plan,demo,ids,nonzero
from reg72_peer import Dual,TEST

STAGES=("B","B2","C")
KINDS=("ticket","stage","stamp","value","missing")
PIN="2109d633bb1d0bd99cd26e8d096bf85587e744a70781658c5a69cb422847f58c"


def run(folder,exe,index,stop,change):
    folder.mkdir()
    ticket=ids(8)[index]
    a,b,d,c=demo(8)[ticket]
    runner=Dual(ticket,a,folder,[str(exe),"--exact",TEST,"--nocapture"])
    try:
        seen=[]
        for n,stage in enumerate(STAGES):
            k,name,key,p,q,kept,more=runner.proposal(stage)
            check(k==ticket and nonzero(key) and q==3*Q//4)
            check(kept==(stage=="C" and a!=b) and p==(q if kept else a*Q))
            if stage=="B":
                left,right=check_plan(a,more)
                token,second,_=more
                first=name
                check(left==key and first!=second)
            elif stage=="B2":
                check(key==token and name==second and more==[])
            else:
                check((more[0],more[1])==(token,(1+2*(a+b+d))*Q//8))
                check(nonzero(more[2]))
            seen.append(stage)
            fields=["VALUE",k,stage,key,str([b,d,c][n])]
            if stage==stop:
                if change=="ticket":
                    fields[1]=ids(8)[(index+1)%16]
                elif change=="stage":
                    fields[2]=STAGES[(n+1)%3]
                elif change=="stamp":
                    fields[3]=right if stage=="B" else left
                    check(fields[3]!=key)
                elif change=="value":
                    fields[4]="2"
                else:
                    check(change=="missing")
                if change!="missing":
                    runner.write((" ".join(fields)+"\n").encode())
                runner.proc.stdin.close()
                while runner.line():
                    pass
                rc=runner.proc.wait(timeout=30)
                err=(folder/(k+".err")).read_bytes()
                raw=(folder/(k+".log")).read_bytes()
                check(rc!=0 and b"unbound observation" in err and b"1 failed" in raw)
                check(raw.count(b"SAMPLE ")==n+1)
                check(all(x not in raw for x in (b"FROZEN ",b"SHADOW ",b"RECOVERED ")))
                return [index,seen,change,rc,"unbound observation"]
            runner.write((" ".join(fields)+"\n").encode())
        k,actual,hidden,head,choice=runner.finish()
        check(k==ticket and nonzero(head) and actual==["sample."+k,a*Q,name,key,p,q,c*Q,kept])
        check(hidden==[a,b,d,more[1],q,first,second,more[2]])
        check(choice==("kept" if a!=b else "used"))
        check(not (folder/(ticket+".err")).read_bytes())
        return [index,seen,change,0,choice]
    finally:
        runner.close()


def main(exe,dest):
    os.umask(0o077)
    with exe.open("rb") as f:
        check(file_digest(f,"sha256").hexdigest()==PIN)
    os.environ.update(HEPTA_PUBLISHED_TEST_PAIR="1",HEPTA_PUBLISHED_TEST_BLANKS="1")
    dest.mkdir()
    jobs=[(0,None,"valid")]
    jobs.extend((1+i*5+j,stage,kind) for i,stage in enumerate(STAGES) for j,kind in enumerate(KINDS))
    jobs.append((1,None,"valid"))
    result=[run(dest/str(i),exe,*job) for i,job in enumerate(jobs)]
    sys.stdout.buffer.write(wire(dict(program=PIN,rows=result)))


if __name__=="__main__":
    main(Path(sys.argv[1]).resolve(strict=True),Path(sys.argv[2]))
