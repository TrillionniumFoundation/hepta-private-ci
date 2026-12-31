"""Exhaustive native HIA reference vs Java on all valid fresh binary leases."""
from pathlib import Path
import sys,os,tempfile,subprocess,json,time
sys.path.insert(0,str(Path(__file__).resolve().parent))
from lease_export import export,sha
HERE=Path(__file__).resolve().parent
JVM=r'''
import java.io.*;
import java.security.*;
import java.util.Arrays;
import static java.lang.StrictMath.*;
class Main {
  public static void main(String[] args)throws Exception{
    byte[] bytes=java.nio.file.Files.readAllBytes(java.nio.file.Path.of(args[0]));
    Lease model=new Lease(new ByteArrayInputStream(bytes));
    try(DataOutputStream out=new DataOutputStream(new BufferedOutputStream(new FileOutputStream(args[1])))){
      System.out.println(model.audit(out));
    }
    int rejected=0;
    for(int i:new int[]{0,47,bytes.length-1}){
      bytes[i]^=1;
      try{new Lease(new ByteArrayInputStream(bytes));}catch(Exception e){rejected++;}
      bytes[i]^=1;
    }
    for(int bit:new int[]{-1,2}){
      try{model.new Relay(1).push(bit);}catch(IllegalArgumentException e){rejected++;}
    }
    Lease.State s=new Lease.State();s.cursor=16;
    try{model.step(s,0);}catch(IllegalArgumentException e){rejected++;}
    Lease.require(rejected==6);
    System.out.println(rejected);
    for(int arm=0;arm<4;arm++){
      int[] ticks={0,0,0};
      for(int length:new int[]{2,9,16}){
        for(int code=0;code<4;code++){
          Lease.Relay r=model.new Relay(arm);
          int value=-1;
          for(int i=0;i<length;i++){
            int bit=i+2==length?code/2:i+1==length?code%2:((i*17+code*53+length*7)^(i*i*41))>>>2&1;
            value=r.push(bit);
          }
          if(value==code)ticks[0]++;
          ticks[1]+=r.renewals;ticks[2]+=r.steps;
        }
      }
      System.out.println(java.util.Arrays.toString(ticks));
    }
  }
}
'''
def check(original,lease,native):
    base,m,data,ids=export(original,lease)
    from memory_field import child,event,np
    from tools.hcsn.leased_stem_20261230.hia_kernel import NativeAffineStep
    backend=NativeAffineStep(native)
    src=(HERE/'Lease.java').read_text()
    with tempfile.TemporaryDirectory()as tmp:
        path=Path(tmp)
        (path/'lease.dat').write_bytes(data)
        (path/'Main.java').write_text(JVM+src[src.index('/**'):])
        t=time.perf_counter()
        r=subprocess.run(['java','-Duser.home='+tmp,'-Djava.io.tmpdir='+tmp,'-Djava.awt.headless=true',str(path/'Main.java'),'lease.dat','vector.bin'],cwd=tmp,text=True,stdout=subprocess.PIPE,timeout=60,check=True)
        sec=time.perf_counter()-t
        result=np.frombuffer((path/'vector.bin').read_bytes(),dtype='>f8').reshape(510,2,-1)
    digest,bad,*scores=r.stdout.splitlines()
    assert list(map(json.loads,scores))==[[3,12,240],[12,12,240],[12,12,240],[3,12,240]]
    arms=[base,child(base,m['projections']['joint']),child(base,m['projections']['hidden']),base]
    rows={1:base.initial()}; ref=[];t=time.perf_counter()
    for i in range(2,512):
        s=rows[i//2];both=[]
        for v in (i%2,None):
            y,s,f=base.step(event(v),s,native=backend)
            assert s.receipt==0 and s.receipt_cursor==-1
            w=[h.readout.astype('f8')@f for h in arms]
            assert np.array_equal(y,w[0])
            both.append(np.concatenate([s.boundary.ravel(),s.ready.ravel(),s.memory.ravel(),f,*w]))
        rows[i]=s;ref.append(both)
    nsec=time.perf_counter()-t;ref=np.asarray(ref)
    dig=lambda a:sha(np.floor(a*1e6+.5).astype('>i8').tobytes())
    assert ref.shape==result.shape==(510,2,499)
    assert digest==dig(result)==dig(ref)
    blocks={'boundary':128,'ready':128,'theta':60,'features':71,'parent':28,'joint':28,'hidden':28,'restored':28}
    e={};a=0;dif=np.abs(result-ref)
    for k,width in blocks.items():
        e[k]=float(dif[:,:,a:a+width].max());a+=width
    assert sha(ref[:,1,316:387].astype('<f8').tobytes())==m['features']
    assert max(e.values())<1e-11
    # Positions 2 and 3 follow fresh state. Older bit is zero for both.
    wanted=np.array([(i%2,(i//2)%2 if i>3 else 0)for i in range(2,512)])
    rank={}
    for j,n in enumerate(('parent','joint','hidden','restored')):
        k=387+28*j+4
        y=result[:,1,k:k+2]
        rank[n]=dict(pairs=int(((y>0)==wanted).all(axis=1).sum()),
                     min_abs=float(abs(y).min()),max_error=float(dif[:,1,k:k+2].max()))
        assert np.array_equal(y>0,ref[:,1,k:k+2]>0)
    assert rank['joint']['pairs']==rank['hidden']['pairs']==510
    assert np.array_equal(result[:,:,387:415],result[:,:,-28:])
    return dict(format='lease29.mobile.numeric.v1',sha256=sha(data),bytes=len(data),parent=base.identity,core=base.core_id,
        native=sha((Path(native)/'affine_step.so').read_bytes()),native_source=backend.receipt['source_sha256'],
        versions=ids,head_case=rank,java_source=sha(src.encode()),vectors=len(ref)*2,numbers=int(ref.size),native_calls=backend.calls,
        max_abs=e,decimal6_digest=digest,bad_input_or_hash_rejections=int(bad),
        arm_counts_pair_renewal_steps=[json.loads(x)for x in scores],cpu_seconds=dict(jvm_including_compile=sec,native=nsec))
if __name__=='__main__': print(json.dumps(check(*sys.argv[1:]),indent=1,sort_keys=True))
