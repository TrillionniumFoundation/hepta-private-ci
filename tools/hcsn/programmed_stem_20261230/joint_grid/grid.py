"""One additional hypothesis after the failures of the four-round experiment."""
from pathlib import Path
import sys
D5=Path(__file__).resolve().parent
sys.path[:0]=[str(D5),str(D5.parent/'joint_adopt')]
from wire import source5
from experiment import current,log
from execute import *
import copy
S5=struct.Struct('<4sH7H4B')
TAIL=slice(70816,70816+8*S5.size)
SOURCE=(1,)*8

def truth(work,build):
    _,n=prepare((work/'deps').resolve())
    from hepta import hia_agent_assembly
    ir=hia_agent_assembly.assemble_program((D5/'route.hepta').read_text())
    obj=n.emit_program_machine(ir)
    assert ir.sha256=='9029fa038165381ba54f1e890f8d8c239d0aac0cd6a33a86b206652c36392820'
    assert sha(obj.object_bytes)=='e668acfb054e3bede1c743f13b82126b9226209e4efa368f36d0cef347668813'
    lib=build/'route.so'
    n.compile_program_machine(obj,program=ir,output=lib,linker='ld')
    f=ct.CDLL(str(lib.resolve())).route
    f.argtypes=[ct.c_uint64]*2
    f.restype=ct.c_uint64
    table=[f(i&1,i>>1) for i in range(4)]
    assert table==[0,1,2,0]
    assert all(f(i,j)==0 for i,j in [(2,1),(1,2),(2,0),(0,2)])
    return table

def grid(j):
    return 64*(1 if j%2==0 else (1<<j)//2)

def writer(work,folder,table,active=None,ceiling=268):
    # A parent has exactly the original 61-byte JRC1 representation.
    info,pkt,manifest=measure(work,folder,SOURCE)
    packet=copy.deepcopy(pkt)
    base=np.fromfile(folder/(info['matrix']+'.u8'),'u1')
    if active is None:
        for h in packet['control']['heads']:
            h.extend([1,1,0,0,0,0])
        return info,packet,manifest
    assert len(active)==7 and set(active)<={0,1} and len(table)==4
    obj,_=model.load('ten_linked')
    b=obj[1][34].ravel()
    assert np.array_equal(b,base) and not base[TAIL].any()
    control=bytearray(np.packbits(base[FIELD],bitorder='little').tobytes())
    for j,flag in enumerate(active):
        control[18+7*j]=1+2*flag
    span=S5.pack(b'SGN1',ceiling,*(grid(j) for j in range(7)),*table)
    b[FIELD]=np.unpackbits(np.frombuffer(control,'u1'),bitorder='little')
    b[TAIL]=np.unpackbits(np.frombuffer(span,'u1'),bitorder='little')
    physical,scores=model.project(obj,None,34)
    v=(scores>0).astype('u1').ravel()
    matrix=sha(physical)
    assert np.array_equal(b,v) and abs(scores).min()>.9
    new(folder/(matrix+'.f32'),physical.tobytes())
    new(folder/(matrix+'.u8'),v.tobytes())
    p=np.fromfile(folder/(info['matrix']+'.f32'),'<u4').reshape(2560,2560)
    q=np.fromfile(folder/(matrix+'.f32'),'<u4').reshape(2560,2560)
    assert sha(p)==info['matrix'] and sha(q)==matrix
    flipped=np.flatnonzero(base!=v)
    assert min(flipped)>=FIELD.start and max(flipped)<TAIL.stop
    mask=p!=q
    cols=np.flatnonzero(mask.any(0))
    save=p[:,cols].copy()
    p[:,cols]=q[:,cols]
    assert sha(p)==matrix
    p[:,cols]=save
    assert sha(p)==info['matrix']
    v=np.fromfile(folder/(matrix+'.u8'),'u1')
    assert np.array_equal(v,b)
    raw=np.packbits(v[FIELD],bitorder='little').tobytes()
    extra=np.packbits(v[TAIL],bitorder='little').tobytes()
    assert raw==control and extra==span
    head,cap,*words=S5.unpack(extra)
    assert head==b'SGN1'
    rows=[list(values)+[words[j],cap,*words[7:]] for j,values in enumerate(struct.iter_unpack('<BBbbbbb',raw[12:]))]
    packet['control']['heads']=rows
    packet['page']=sha(v)
    data=dict(mode=(1,*(row[6] for row in rows)),matrix=matrix,page=sha(v),code=sha(raw+extra),image=sha(obj[1]),
              low=float(abs(scores).min()),cells=rows,tail=extra.hex(),bits=len(flipped),columns=len(cols),
              scalars=int(mask.sum()),reserve=71680-TAIL.stop)
    return data,packet,manifest

def observe(binary,edition,cases,diagnose=False):
    info,pkt,manifest=edition
    all_y=[]
    trace=sha256()
    for off in range(0,len(cases),512):
        batch=cases[off:off+512]
        payload=[request(x) for x in batch]
        out=json.loads(subprocess.check_output([str(binary.resolve())],cwd=binary.parent,input=encoded(dict(pkt,cases=payload))))
        assert out['manifest']==manifest and out['calls']==len(out['results'])==len(payload)
        for case,(mask,stem,rows) in zip(batch,out['results']):
            assert mask==3 and len(rows)==7 and int(stem,16)
            idx,kind,a,d,e=case
            for j,row in enumerate(rows):
                drive,y,conf,ood,proof,ckpt,semantic,op,result,cost,rejected=row
                assert all(int(x,16) for x in [proof,ckpt,semantic,op,result]) and cost>=0
                true=64*target(j,a,d)
                if kind=='upstream':true=-true
                local=kind if idx==j else 'clean'
                clash=local in ('single','both','tap')
                # Independent reference works with the latent task and the type of intervention.
                # Neither is given to the routing expression in the consumer.
                valid,cap,*codes=pkt['control']['heads'][j][7:]
                if not clash:expect=true
                elif info['mode'][j+1]==1:expect=None
                else:
                    if local=='single':k=1 if abs(e)<=cap else 0
                    elif local=='both':k=int(abs(e)<=cap)+2*int(e%valid==0)
                    else:k=2+int(abs(2*true)<=cap)
                    key=codes[k]
                    expect=[None,(-true if local=='tap' else true),true+(e if local!='tap' else 0)][key]
                assert rejected==clash
                if expect is None:assert (drive,y,conf,ood)==(0,2,0,1000000)
                else:assert (drive,y,conf,ood)==(expect,answer(expect),1000000,0)
                if not diagnose and y!=2:assert drive==true
                trace.update(bytes((y,int(rejected))))
            all_y.append(rows[idx][1])
    assert len(all_y)==len(cases)
    return all_y,dict(n=len(cases),trace=trace.hexdigest(),selected=sha(bytes(all_y)))
