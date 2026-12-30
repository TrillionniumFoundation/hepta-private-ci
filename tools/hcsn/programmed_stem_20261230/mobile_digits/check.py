"""Compile Java 8 and D8 locally, exercise the JVM, compare an independent integer oracle."""
from hashlib import sha256
from itertools import product
from pathlib import Path
from struct import unpack, pack
import json
import os
import subprocess
import sys
import tempfile
from zipfile import ZipFile, ZipInfo, ZIP_STORED

from frame import HERE, DATA, SIZE, frame, require

REF='8e57ad4702544625dd9894e9184d58bd8047b4b0349d959c0ed72959388cb7bf'
CLASS='HeptaDigits'
SCHEMA='hepta.lab.mobile-digits.v1'
DENY={'authority':'DENY_ALL','external_actions':0,'persisted':False}
REFUSE=dict(schema=SCHEMA,ok=False,**DENY)


def digest(data):
    return sha256(data).hexdigest()


def exercise(answer,data):
    w = unpack('<46080i',data[80:80+184320])
    x = unpack('<23040i',data[80+184320:])
    require(len(data)==SIZE and max(map(abs,w+x))<=2**24)
    require(answer['key_sha256']==digest(data[80:80+184320]))
    require(answer['input_sha256']==digest(data[80+184320:]))
    scores = []
    predictions = []
    fused = []
    accepted = []
    for k,group in product(range(1,5),range(2)):
        by_mode = []
        for mode in range(3):
            winners=[]
            for row in range(10):
                offset=((group*3+mode)*10+row)*384
                features=x[offset:offset+384]
                def dot(h,d):
                    pos=((mode*4+h)*10+d)*384
                    return sum(a*b for a,b in zip(features,w[pos:pos+384]))
                values=[max(dot(h,d) for h in range(k)) for d in range(10)]
                scores.extend(values)
                top=max(values)
                winners.append(values.index(top) if values.count(top)==1 else -1)
            by_mode.append(winners)
            predictions.extend(winners)
        matching=[p if p==o==v and p>=0 else -1 for p,o,v in zip(*by_mode)]
        fused.extend(matching)
        accepted.append(sum(v>=0 for v in matching))
    raw=(DATA/'TEST.json').read_bytes()
    require(digest(raw)==REF)
    reference=json.loads(raw)
    leaders=[v for prefix in reference['leaders'] for group in prefix for mode in group for v in mode]
    require(predictions==leaders==answer['leaders'])
    require(digest(pack('<2400q',*scores))==reference['scores_sha256']==answer['scores_sha256'])
    require(answer['fused']==fused and answer['accepted']==accepted)
    require(answer['state']==[fused.count(i) for i in [*range(10),-1]])
    require(answer['prefix_steps']==37 and answer['restore_replay_equal'] and answer['weights_restored'])
    changes=sum(y in (0,1) and (i//10)%3==1 for i,y in enumerate(predictions))
    require(answer['temporary_weight_changes_to_predictions']==changes)
    # Independent count using a histogram product instead of replaying the Java loop.
    all_agree=0
    for k in range(4):
        mode_predictions=[[predictions[60*k+30*g+10*m+i] for g,i in product(range(2),range(10))]
                          for m in range(3)]
        p,o,v=mode_predictions
        all_agree+=sum(p.count(i)*o.count(i)*v.count(i) for i in range(10))
    require(answer['wrong_regroupings']==answer['guarded_regrouping_rejections']==4*(20**3-20))
    require(answer['raw_regrouping_accepts']==all_agree-sum(accepted))
    require(all(answer[k]==v for k,v in DENY.items()))
    return dict(score_vectors=240,scalar_scores=2400,leader_matches=len(leaders),
        individual_correct=sum(p==i%10 for i,p in enumerate(predictions)),
        fused_correct=sum(p==i%10 for i,p in enumerate(fused)),fused_wrong=sum(p>=0 and p!=i%10 for i,p in enumerate(fused)),
        rejected=fused.count(-1),reference_sha256=REF)


def altered(b):
    yield 'empty',b''
    for i in (1,15,79,80,184399,184400,len(b)-1):
        yield 'truncated_'+str(i),b[:i]
    yield 'trailing',b+b'\0'
    for i in (0,7,8,12,16,48,80,184400,len(b)-1):
        yield 'flip_'+str(i),b[:i]+bytes([b[i]^1])+b[i+1:]
    yield 'huge_length',b[:8]+b'\xff'*4+b[12:]
    size=384*4
    for key,off,pin,extent in [('keys',80,16,120*size),('examples',184400,48,60*size)]:
        q=bytearray(b)
        q[off:off+2*size]=b[off+size:off+2*size]+b[off:off+size]
        yield key+'_swapped',bytes(q)
        q[pin:pin+32]=sha256(q[off:off+extent]).digest()
        yield key+'_swapped_updated_header',bytes(q)


def run():
    data=frame()
    target=HERE/'.build'
    target.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target) as s:
        work=Path(s)
        env=dict(os.environ,TMPDIR=s)
        def launch(*args,source=b''):
            return subprocess.run(args,input=source,cwd=work,env=env,check=True,timeout=50,
                                  stdout=subprocess.PIPE,stderr=subprocess.PIPE).stdout
        version=launch('javac','--version').decode().strip()
        tool=launch('d8','--version').decode().strip().split(' (')[0]
        source=HERE/(CLASS+'.java')
        launch('javac','-J-XX:-UsePerfData','--release','8','-g:none','-encoding','US-ASCII',
               '-d',s,str(source))
        compiled=work/(CLASS+'.class')
        require(list(work.glob('*.class'))==[compiled])
        bytecode=compiled.read_bytes()
        require(bytecode[:8]==b'\xca\xfe\xba\xbe\x00\x00\x004')
        def jvm(payload):
            b=launch('java','-XX:-UsePerfData','-cp',s,CLASS,source=payload)
            require(b.count(b'\n')==1 and b.endswith(b'\n'))
            return b,json.loads(b)
        raw,answer=jvm(data)
        require(answer['ok'] and answer['schema']==SCHEMA and raw==jvm(data)[0])
        oracle=exercise(answer,data)
        rejected=[]
        for name,packet in altered(data):
            require(jvm(packet)[1]==REFUSE)
            rejected.append(name)
        out=work/'dex'
        out.mkdir()
        launch('d8','--min-api','26','--release','--output',str(out),str(compiled))
        dex=(out/'classes.dex').read_bytes()
        require(dex[:4]==b'dex\n' and int.from_bytes(dex[32:36],'little')==len(dex))
        require(int.from_bytes(dex[96:100],'little')==1 and b'LHeptaDigits;\0' in dex)
        jar=work/(CLASS+'.jar')
        with ZipFile(jar,'w',compression=ZIP_STORED) as z:
            z.writestr(ZipInfo('classes.dex',(1980,1,1,0,0,0)),dex)
        with ZipFile(jar,'r') as z:
            require(z.namelist()==['classes.dex'] and z.read('classes.dex')==dex)
        files={'HeptaDigits.class':bytecode,'classes.dex':dex,'HeptaDigits.jar':jar.read_bytes()}
        for key,body in files.items():
            (target/key).write_bytes(body)
        return dict(schema='hepta.lab.mobile-digits-desktop.v1',**DENY,
            javac=version,d8=tool,bytecode_major=52,min_api=26,dex_classes=1,
            dex_executed=False,device_runs=0,jvm_runs=2,jvm_repeat_match=True,
            rejected_frames=rejected,frame_bytes=len(data),frame_sha256=digest(data),
            stdout_bytes=len(raw),stdout_sha256=digest(raw),oracle=oracle,
            source={n:digest((HERE/n).read_bytes()) for n in ['HeptaDigits.java','frame.py','check.py']},
            artifacts={k:dict(bytes=len(v),sha256=digest(v)) for k,v in files.items()},
            scores_sha256=answer['scores_sha256'],accepted=answer['accepted'],state=answer['state'],
            temporary_weight_changes_to_predictions=answer['temporary_weight_changes_to_predictions'],
            wrong_regroupings=answer['wrong_regroupings'],raw_regrouping_accepts=answer['raw_regrouping_accepts'],
            guarded_regrouping_rejections=answer['guarded_regrouping_rejections'],
            restore_replay_equal=answer['restore_replay_equal'],weights_restored=answer['weights_restored'])


if __name__=='__main__':
    if len(sys.argv)!=1:
        raise SystemExit('python3 -B check.py')
    print(json.dumps(run(),sort_keys=True,separators=(',',':')))
