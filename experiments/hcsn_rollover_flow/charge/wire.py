"""Execute the online variable-width rule before launching the physical winner."""
import sys
import json
from pathlib import Path
import subprocess
import tempfile
from math import floor
from fractions import Fraction as Q
import numpy as np

from charge import adaptive as B,salvage as S,integer
from charge.tied import TASKS,ROOT,iter_tied
from implicit.cell import TABLE
from overwrite.replay import norm

DEST=ROOT/"wire.json"

# The producer retains one 25-bit reading. Only the top b bits are available to
# the receiver after completing round b. Byte padding is local to each message.
BUS=r'''
        std::vector<unsigned> prefix(c,0);
        for(int b=19;b<=25;b++){
            int take=b==19?19:1;
            std::vector<unsigned char> msg((take*c+7)/8);
            for(int j=0;j<c;j++){
                unsigned suffix=(fine[j]>>(25-b))&((1u<<take)-1);
                for(int k=0;k<take;k++){
                    int id=j*take+k;
                    msg[id/8]|=((suffix>>k)&1u)<<(id%8);
                }
            }
            unsigned best=0,runner=0;
            for(int j=0;j<c;j++){
                prefix[j]<<=take;
                for(int k=0;k<take;k++){
                    int id=j*take+k;
                    prefix[j]|=unsigned((msg[id/8]>>(id%8))&1)<<k;
                }
                unsigned v=prefix[j];
                if(v>best){runner=best;best=v;}
                else if(v>runner)runner=v;
            }
            const unsigned char request=best-runner<=cuts[b-19];
            if(request){ check(b<25);continue; }
            for(int j=0;j<c;j++){
                record[j][8]=prefix[j];
                record[j][19]=b;
                score[j]=std::ldexp(double(prefix[j])+.5-(1<<(b-1)),-b)/20./(.45*alpha);
            }
            break;
        }
'''


def build(tmp):
    source=(ROOT/"stream.cpp").read_text()
    read="check(fread(w.data(),sizeof(Input),c,stdin)==size_t(c));"
    def once(a,b):
        nonlocal source
        assert source.count(a)==1
        source=source.replace(a,b)
    once(read,"bool shared=alpha==2.; if(shared)"+read)
    once("        Input x;",'''        Input x;
        std::array<std::uint32_t,7> cuts;
        check(fread(&alpha,8,1,stdin)==1 && alpha>0.);
        check(fread(cuts.data(),4,7,stdin)==7);
        '''+"if(!shared)"+read)
    once("std::vector<unsigned char> packet((19*c+7)/8);","std::vector<unsigned> fine(c);")
    lo=source.index("            double alt=uncentered.tick")
    hi=source.index("        const int age=",lo)
    source=source[:lo]+r'''
            check(final>-.025 && final<.025);
            auto bin=std::floor(std::ldexp(20.L*final,25))+(1<<24);
            check(bin>=0 && bin<(1<<25));
            fine[j]=unsigned(bin);
        }
'''+BUS+source[hi:]
    once("/1.e-5,","/1.e-6,")
    cpp=Path(tmp)/"wire.cpp"
    cpp.write_text(source)
    exe=cpp.with_suffix("")
    subprocess.run(["g++","-O3","-std=c++17","-ffp-contract=off","-I",ROOT,cpp,"-o",exe],check=True)
    return exe


def protocol(words,alpha,above):
    prefix=[0]*len(words)
    total=0
    for b in B.BITS:
        take=19 if b==19 else 1
        suffix=[(x>>(25-b))%2**take for x in words]
        part,size=integer.exchange(suffix,take)
        total+=size
        prefix=[(x<<take)+k for x,k in zip(prefix,part,strict=True)]
        best=runner=0
        for x in prefix:
            if above(x,best):
                best,runner=x,best
            elif above(x,runner):
                runner=x
        accept=above(best-runner,B.cutoff(b,alpha))
        if b<25:
            ack,count=integer.exchange([int(not accept)],1)
            total+=count
            assert bool(ack[0])!=accept
        if accept:
            return prefix,b,total
    raise ArithmeticError("insufficient separation")


def trial(exe,rows,reported,above):
    n=len(rows)
    c=len(rows[0][3])
    shared=all(row[1] is rows[0][1] for row in rows)
    buf=[TABLE.astype("<f8").tobytes(),np.array([n,c,2,32],"<i4").tobytes(),
         np.array([2. if shared else 1.],"<f8").tobytes()]
    if shared:
        buf.append(np.asarray(rows[0][1].T,dtype="<f8").tobytes())
    for x,w,s,*_ in rows:
        a=B.scale(s)
        buf.extend([np.array([float(a)],"<f8").tobytes(),
                    np.array([B.cutoff(b,a) for b in B.BITS],"<u4").tobytes(),
                    b"" if shared else np.asarray(w.T,dtype="<f8").tobytes(),np.asarray(x,dtype="<f8").tobytes()])
    out=subprocess.run([exe],input=b"".join(buf),check=True,stdout=subprocess.PIPE)
    z=np.frombuffer(out.stdout,"<f8").reshape(n,c,21)
    assert np.isfinite(z).all() and (z[:,:,20]==2).all()
    target=np.array([row[3].argmax() for row in rows])
    mask=np.eye(c,dtype=bool)[target]
    np.testing.assert_array_equal(z[:,:,9],-.5*mask)
    q=np.max(abs(z[:,:,13:15]),axis=2)
    assert q[mask].min()-.007>.0145>q[~mask].max()+.007
    assert norm(z[:,:,11],z[:,:,12]).max()<.0003 and norm(z[:,:,16],z[:,:,17]).max()<.0003
    assert max(abs(z[:,:,j]).max() for j in (6,10,15))<.53
    hist=np.zeros(7,dtype=int)
    serial=two=always=0
    for i,row in enumerate(rows):
        codes=[floor(20*Q(float(x))*2**25)+(1<<24) for x in z[i,:,7]]
        a=B.scale(row[2])
        prefix,b,cost=protocol(codes,a,above)
        np.testing.assert_array_equal(z[i,:,8],prefix)
        assert (z[i,:,19]==b).all()
        assert int(np.argmax(prefix))==target[i]
        if b>19:
            assert sorted(codes)[-1]-sorted(codes)[-2]>B.cutoff(25,a)
        if i in reported:
            hist[b-19]+=1
            serial+=cost
            two+=(19*c+7)//8+1+(b>19)*((6*c+7)//8)
            always+=(25*c+7)//8
    assert int(hist.sum())==len(reported)
    return dict(rows=n,reported=len(reported),histogram=hist.tolist(),changed=0,
                serial_bytes=int(serial),jump_bytes=int(two),fixed_bytes=int(always))


def run(data):
    above,_=integer.source()
    result={}
    with tempfile.TemporaryDirectory() as tmp:
        exe=build(tmp)
        for (task,seed),rows in S.samples(data).items():
            name=f"{task}.{seed}"
            result[name]=trial(exe,rows,range(1,len(rows),2),above)
            print(name,result[name],flush=True)
        for name in TASKS:
            it=iter_tied(data,name)
            item=next(t for t in it if t["step"]==64)
            it.close()
            x=item["x"]
            score=x@item["w"]
            rows=[(v,item["w"],item["grid"]["scale"],s) for v,s in zip(x,score,strict=True)]
            result[name]=trial(exe,rows,range(len(x)),above)
            print(name,result[name],flush=True)
    return result


def report(rows):
    for special,count in ((True,51),(False,3847)):
        group=[r for key,r in rows.items() if ("." in key)==special]
        assert len(group)==(5 if special else 3)
        assert sum(z["reported"] for z in group)==count
        assert all(z["reported"]==sum(z["histogram"]) and z["changed"]==0 for z in group)
        assert sum(z["rows"] for z in group)==count*(1+int(special))
        print(count,np.sum([z["histogram"] for z in group],axis=0),
              [sum(z[k+"_bytes"] for z in group) for k in ("serial","jump","fixed")])


if __name__=="__main__":
    assert __debug__ and B.LAST==25
    if len(sys.argv)>1:
        result=run(sys.argv[1])
        report(result)
        if "--write" in sys.argv:
            DEST.write_text(json.dumps(result,indent=2)+"\n")
        assert result==json.loads(DEST.read_text())
    else:
        report(json.loads(DEST.read_text()))
