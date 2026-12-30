"""JVM validation and D8 build only. No device operations."""
from hashlib import sha256
from pathlib import Path
import json
import os
import shutil
from struct import pack,iter_unpack
import subprocess
import sys
import tempfile
from zipfile import ZIP_STORED,ZipFile,ZipInfo

from frame import MODEL,FRAME,frame

ROOT=Path(__file__).resolve().parent
NAME='HeptaSheet'
DENY=dict(authority='DENY_ALL',persisted=False,external_actions=0)
REFUSE=dict(schema='hepta.lab.mobile-sheet.v1',ok=False,**DENY)

# Test-only JVM class, explicitly excluded from the D8 invocation.
HARNESS=r"""
import java.io.ByteArrayInputStream;
import java.util.Arrays;
public final class BadFrames {
    private static int n=0;
    private static void reject(byte[] data) throws Exception {
        try { HeptaSheet.evaluate(new ByteArrayInputStream(data)); }
        catch (IllegalArgumentException ex) { ++n; return; }
        throw new AssertionError("accepted variant "+n);
    }
    public static void main(String[] args) throws Exception {
        byte[] b=new byte[232];
        for (int i=0;i<b.length;++i) {
            int k=System.in.read();
            if (k<0) throw new AssertionError();
            b[i]=(byte)k;
        }
        String answer=HeptaSheet.evaluate(new ByteArrayInputStream(b));
        for (int i=0;i<b.length;++i) {
            reject(Arrays.copyOf(b,i));
            for (int bit=0;bit<8;++bit) {
                byte[] x=b.clone();
                x[i]^=(byte)(1<<bit);
                reject(x);
            }
        }
        for (int i=0;i<256;++i) {
            byte[] x=Arrays.copyOf(b,233);
            x[232]=(byte)i;
            reject(x);
        }
        for (int i=40;i<232;++i) {
            int bound=i%2==0 ? 6 : 4;
            byte[] x=b.clone();
            x[i]=(byte)((x[i]+1)%bound);
            reject(x);
            x[i]=(byte)-1;
            reject(x);
            x[i]=(byte)bound;
            reject(x);
        }
        if (!HeptaSheet.evaluate(new ByteArrayInputStream(b)).equals(answer)) throw new AssertionError();
        System.out.println(n);
    }
}
"""


def require(ok):
    if not ok:
        raise ValueError('unexpected JVM or DEX result')


def digest(data):
    return sha256(data).hexdigest()


def numbers(values):
    return digest(pack('<'+'q'*len(values),*values))


def oracle(data):
    # Independent column reductions. Reconstruct journal from the last occurrence per column.
    rows=[[((r+3)*(c+5)*17+11*c)%97-35+4*r for c in range(4)] for r in range(12)]
    columns=list(zip(*rows))
    pairs=list(iter_unpack('bb',data[40:]))
    result=[]
    history=[]
    last={}
    for i,(op,c) in enumerate(pairs,1):
        v=columns[c]
        n=[v[0],max(v),min(v),len(v),sum(v),sum(v)][op]
        d=12 if op==5 else 1
        result.append([n,d])
        history.extend((op,c,*last.get(c,(0,0,0)),i,n,d))
        last[c]=(i,n,d)
    require(len(set(pairs))==24 and len(result)==96)
    return dict(schema=REFUSE['schema'],ok=True,model_sha256=MODEL,frame_sha256=FRAME,**DENY,
        table_sha256=numbers(sum(rows,[])),trace_sha256=numbers(history),steps=96,
        rollback_steps=96,restored_empty=True,replay_equal=True,results=result)


def variants(b):
    yield 'empty',b''
    yield 'truncated',b[:-1]
    yield 'extra',b+b'\0'
    yield 'version',b'HSTABLE2'+b[8:]
    yield 'wrong_model',b[:8]+bytes(32)+b[40:]
    yield 'negative_op',b[:40]+b'\xff'+b[41:]
    yield 'negative_column',b[:41]+b'\x80'+b[42:]
    yield 'op_6',b[:40]+b'\x06'+b[41:]
    yield 'column_4',b[:41]+b'\x04'+b[42:]
    yield 'valid_range_substitution',b[:40]+b'\x05'+b[41:]
    yield 'reordered',b[:40]+b[42:44]+b[40:42]+b[44:]


def build():
    target=ROOT/'.build'
    target.mkdir(exist_ok=True)
    d8=shutil.which('d8')
    require(d8)
    with tempfile.TemporaryDirectory(dir=target) as t:
        work=Path(t)
        env=dict(PATH='/usr/bin:/bin',HOME=t,TMPDIR=t,LANG='C.UTF-8',
            XDG_CACHE_HOME=t,XDG_CONFIG_HOME=t,ANDROID_SDK_ROOT='/opt/android-sdk',
            ANDROID_USER_HOME=t,ANDROID_SDK_HOME=t,
            JAVA_TOOL_OPTIONS='-XX:ActiveProcessorCount=2 -XX:TieredStopAtLevel=1 -XX:-UsePerfData -Djava.io.tmpdir='+t+' -Duser.home='+t)
        def run(*argv,stdin=b''):
            cmd=subprocess.run(argv,input=stdin,cwd=work,env=env,stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,timeout=160)
            if cmd.returncode:
                raise RuntimeError(Path(argv[0]).name+' '+cmd.stderr.decode('utf8','replace')[-1400:])
            return cmd.stdout
        def main(data,*args):
            raw=run('/usr/bin/java','-cp',t,NAME,*args,stdin=data)
            require(raw.endswith(b'\n') and raw.count(b'\n')==1 and len(raw)<=4096)
            return raw,json.loads(raw)
        javac=run('/usr/bin/javac','--version').decode().strip()
        d8version=run(d8,'--version').decode().strip().split(' (')[0]
        opts=['/usr/bin/javac','--release','8','-Xlint:-options','-g:none','-encoding','US-ASCII','-d',t]
        run(*opts,ROOT/(NAME+'.java'))
        compiled=work/(NAME+'.class')
        require(list(work.glob('*.class'))==[compiled])
        bytecode=compiled.read_bytes()
        require(bytecode[:8]==bytes.fromhex('cafebabe00000034'))
        packet=frame()
        raw,answer=main(packet)
        expected=oracle(packet)
        require(raw==main(packet)[0] and answer==expected)
        require(all(type(z) is int for row in answer['results'] for z in row))
        failed=[]
        for name,variant in variants(packet):
            require(main(variant)[1]==REFUSE)
            failed.append(name)
        require(main(packet,'unexpected')[1]==REFUSE)
        probe=work/'BadFrames.java'
        probe.write_text(HARNESS)
        run(*opts,'-cp',t,probe)
        rejects=int(run('/usr/bin/java','-cp',t,'BadFrames',stdin=packet))
        require(rejects==232*9+256+192*3)
        output=work/'dex'
        output.mkdir()
        run(d8,'--min-api','26','--release','--no-desugaring','--output',output,compiled)
        dex=(output/'classes.dex').read_bytes()
        require(dex[:4]==b'dex\n' and len(dex)==int.from_bytes(dex[32:36],'little'))
        require(int.from_bytes(dex[96:100],'little')==1 and b'LHeptaSheet;\0' in dex)
        require(not any(tag in dex for tag in [b'BadFrames',b'Ljava/io/File',b'Ljava/net/',b'Landroid/',
            b'Ljava/lang/Runtime',b'Ljava/lang/Process',b'getenv',b'getProperty']))
        jar=work/(NAME+'.jar')
        with ZipFile(jar,'w',compression=ZIP_STORED) as z:
            z.writestr(ZipInfo('classes.dex',(1980,1,1,0,0,0)),dex)
        with ZipFile(jar) as z:
            require(z.namelist()==['classes.dex'] and z.read('classes.dex')==dex and z.testzip() is None)
        artifacts={NAME+'.class':bytecode,NAME+'.jar':jar.read_bytes(),'classes.dex':dex,
                   'proposal.bin':packet,'jvm.json':raw}
        for n,data in artifacts.items():
            (target/n).write_bytes(data)
        return dict(schema='hepta.lab.mobile-sheet-desktop.v1',**DENY,device_runs=0,
            dex_executed=False,javac=javac,d8=d8version,min_api=26,bytecode_major=52,dex_classes=1,
            frame_bytes=len(packet),model_sha256=MODEL,frame_sha256=digest(packet),
            source={n:digest((ROOT/n).read_bytes()) for n in ('frame.py','check.py',NAME+'.java')},
            artifacts={k:dict(bytes=len(v),sha256=digest(v)) for k,v in artifacts.items()},
            receipt=answer,steps_matched=96,unique_formula_pairs=24,rollback_verified=True,
            jvm_repeat_equal=True,frame_rejection_attempts=rejects,rejected_main_cases=failed,
            nonempty_args_rejected=True)


if __name__=='__main__':
    require(len(sys.argv)==1)
    print(json.dumps(build(),sort_keys=True,indent=2))
