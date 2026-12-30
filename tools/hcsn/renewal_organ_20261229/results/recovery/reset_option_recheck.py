"""New coupled but independently generated finite-task worlds for a frozen physical bank."""
import argparse,base64,hashlib,json,math,statistics,struct,sys,tempfile,zlib
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import history_reset_option as model
from history_reset_option import START,SIG,Q,choose,check,digest,g,reflect,interp,quant
def draw(p,w,k,channel):
    h=hashlib.sha256(f'hcsn-option-recheck-01:{p}:{w}:{k}:{channel}'.encode()).digest()
    x,y=struct.unpack_from('>2Q',h)
    return (x+.5)/2**64,(y+.5)/2**64

def run(weights,native):
    trials=0;counter=hashlib.sha256()
    def play(p,w,policy,allow):
        nonlocal trials
        x,m=START[w%8];cost=0.
        for k in range(6,-1,-1):
            if not k:barrier=continuation=0
            else:
                b,table=policy[k-1]
                barrier=b[m]
                continuation=quant(interp(table[m],x))if allow else 0
            args=(quant(Q*g(x,m)),barrier,continuation,k,allow)
            a=choose(*args)
            if native:
                observed=native(1,args)[0];check(observed==a);a=observed
            trials+=1;counter.update(struct.pack('<5IB',*args,a))
            if a==0:
                prob=g(x,m);s=draw(p,w,0,2)[0]<prob
                return int(s)-cost,prob-cost
            if a==1:
                cost+=(.039,.029)[m]
                m=int(draw(p,w,k,1)[0]>=(.9,.25)[m])
                x=.6
            else:
                check(allow and k>0)
                u,v=draw(p,w,k,0)
                dx=SIG[p]*math.sqrt(.2)*math.sqrt(-2*math.log(u))*math.cos(2*math.pi*v)
                x=reflect(x+dx);cost+=.006
        raise ValueError('missed deadline')
    result={}
    def summarize(rows):
        centers=[statistics.mean(rows[i:i+8])for i in range(0,len(rows),8)]
        check(len(centers)==1024)
        mu=statistics.mean(centers);half=2.66*statistics.stdev(centers)/32
        return [mu,mu-half,mu+half]
    for p in range(3):
        x=[];y=[]
        for w in range(8192):
            x.append(play(p,w,weights[1][p],1));y.append(play(p,w,weights[0],0))
        result[str(SIG[p])]={}
        for j,metric in enumerate(('realized','propensity')):
            delta=[a[j]-b[j]for a,b in zip(x,y)]
            result[str(SIG[p])][metric]=dict(coarse_wait=statistics.mean(a[j]for a in x),
                reset_only=statistics.mean(b[j]for b in y),paired=summarize(delta),
                gain=sum(v>1e-12 for v in delta),loss=sum(v< -1e-12 for v in delta))
    return dict(choices=trials,trace_sha256=counter.hexdigest(),profiles=result,worlds=24576,runs=49152)
def main():
    p=argparse.ArgumentParser()
    p.add_argument('--compiler',type=Path)
    p.add_argument('--bank',type=Path,default=HERE/'reset_option.bin.zlib.b64')
    a=p.parse_args()
    proto=digest((HERE/'RESET_OPTION_RECHECK_ZH.md').read_bytes())
    check(proto=='01c433cb59a972b3d2c524174cf04de086636b5d2b40e4775fae468767f1ce19')
    check(not a.bank.is_symlink()and a.bank.stat().st_size<30000)
    z=zlib.decompressobj()
    b=z.decompress(base64.b64decode(a.bank.read_bytes().strip(),validate=True),46425)
    check(z.eof and not z.unused_data and not z.unconsumed_tail and digest(b)=='3b480a1880297cb9d889f261aa5403e4ecdb01aab3b344cbb8cf95d0b520ace6')
    bank=model.loadbank(b)
    out=run(bank,None)
    if a.compiler:
        with tempfile.TemporaryDirectory(prefix='newworld_',dir=HERE)as tmp:
            info,so=model.build(a.compiler,HERE/'reset_option.hepta',Path(tmp));check(info==model.EXPECTED)
            check(run(bank,model.hostlib(so))==out)
            out['build']=info
    out.update(protocol_sha256=proto,bank_sha256=digest(b))
    print(json.dumps(out,sort_keys=True,indent=1))
if __name__=='__main__':main()
