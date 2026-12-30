"""Use only the existing packed templates and sensor vectors. No answer file is opened."""
from hashlib import sha256
from itertools import product
import importlib.util
import os
from pathlib import Path
from random import Random
from struct import pack
import subprocess

from host import require,MAX_OPEN

HERE=Path(__file__).resolve().parent
SRC=HERE.parent/'mobile_digits'
PINS={'HeptaDigits.java':'2bacd18c3897ab5915a5c8a9dfd1590471b3f3647540c5ff2c5ed2935cfb1b6f',
      'frame.py':'33ee3d391e39d8856bf95c970a56cfb1ee7b9cf037d8bfda7cd6c9379d86622a'}
STRIDE=384*4


def pinned(name):
    b=(SRC/name).read_bytes()
    require(sha256(b).hexdigest()==PINS[name])
    return b.decode('ascii')


def materials():
    pinned('frame.py')
    spec=importlib.util.spec_from_file_location('frame',SRC/'frame.py')
    frame=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(frame)
    keys=frame.body('KEYS',frame.KEYS,120)
    raw=frame.body('TEST',frame.TEST,60)
    # Extract modality blocks. Discard both the group and all original row numbers.
    buckets=[[],[],[]]
    for block in range(6):
        start=block*10*STRIDE
        part=raw[start:start+10*STRIDE]
        buckets[block%3].extend(part[i:i+STRIDE] for i in range(0,len(part),STRIDE))
    for m,pool in enumerate(buckets):
        Random(19412+m).shuffle(pool)
    require([len(g) for g in buckets]==[20,20,20])
    return keys,buckets


def schedule(buckets):
    # Take every independent triple. No index equality, similarity or label matching.
    panel=list(product(*buckets))
    require(len(panel)==MAX_OPEN)
    Random(31003).shuffle(panel)
    return panel


def compile_sensor(work,weights):
    raw=pinned('HeptaDigits.java')
    def block(start,end):
        i=raw.index(start)
        return raw[i:raw.index(end,i)]
    inserted=''.join([
        block('    private static final int WIDTH','    private static final int TEST_BYTES'),
        block('    private static final String KEYS','    private static final String TEST'),
        block('    private static final String HEX','    private static int[] unpack('),
        block('    private static int[] unpack(','    private static String intsHash('),
        block('    private static long dot(','    private static String classify(')])
    src=(HERE/'BindingSensor.java.in').read_text()
    require(src.count('/* INSERT_PINNED_JAVA */')==1)
    java=src.replace('/* INSERT_PINNED_JAVA */',inserted)
    target=work/'BindingSensor.java'
    target.write_text(java)
    env=dict(os.environ,TMPDIR=str(work))
    subprocess.run(['javac','-J-XX:-UsePerfData','--release','8','-Xlint:-options','-g:none','-encoding','US-ASCII',target.name],
                   cwd=work,env=env,check=True,timeout=30)
    require((work/'BindingSensor.class').read_bytes()[:8]==bytes.fromhex('cafebabe00000034'))
    def predict(items):
        n=len(items)
        require(0<n<=24000)
        # The only query fields presented to the JVM are mode and the 384 signed integers.
        buf=bytearray(weights)
        buf.extend(pack('<I',n))
        for event in items:
            buf.append(event.mode)
            buf.extend(event.payload)
        out=subprocess.run(['java','-XX:-UsePerfData','-cp',str(work),'BindingSensor'],cwd=work,
                           env=env,input=buf,stdout=subprocess.PIPE,check=True,timeout=55).stdout
        require(len(out)==4*n and max(out)<=10)
        return [tuple(v-1 for v in out[i:i+4]) for i in range(0,len(out),4)]
    return predict,sha256(java.encode()).hexdigest()


def independent(weights,pools):
    # Validate each distinct sensor reading against the same templates by integer arithmetic.
    from struct import unpack
    w=unpack('<46080i',weights)
    memo={}
    for m,pool in enumerate(pools):
        for payload in pool:
            x=unpack('<384i',payload)
            winner=[]
            values=[-10**30]*10
            for k in range(4):
                for j in range(10):
                    pos=((m*4+k)*10+j)*384
                    z=sum(a*b for a,b in zip(x,w[pos:pos+384]))
                    values[j]=max(values[j],z)
                winner.append(values.index(max(values)) if values.count(max(values))==1 else -1)
            memo[m,payload]=tuple(winner)
    return memo
