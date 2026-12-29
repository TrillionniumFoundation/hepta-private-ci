"""Re-open one frozen child, evaluate every capture, and save aggregate evidence only."""
import sys,json,io
from pathlib import Path
import numpy as np
from PIL import Image,ImageFile
import PIL
import tempfile
from family import (fetch,NAMES,SIZES,key,get_stem,Native,Selector,selection,verify,old,flow,ROOT,
                    require,sha,canonical,observations,direct,readout,count)
from compile_one import freeze


def captures(index,plan,folder):
    require(PIL.__version__=='13.0.0','Pillow')
    ImageFile.LOAD_TRUNCATED_IMAGES=False
    digests=[]
    contents=[]
    for row in selection(index,plan):
        f=folder/fetch.file_name(row)
        require(not f.is_symlink() and f.is_file(),'complete private sample')
        data=fetch.check_jpeg(f.read_bytes(),row)
        with Image.open(io.BytesIO(data)) as im:
            require(im.format=='JPEG','file')
            im.load()
            contents.append(im.convert('RGB').resize((32,32),Image.Resampling.BILINEAR).tobytes())
        digests.append(sha(data))
    rgb=b''.join(contents)
    frames=np.frombuffer(rgb,np.uint8).reshape(21,24,32,32,3).astype(float)/255.
    windows=np.stack([f[j:j+8] for f in frames for j in range(17)])
    return windows[:,:4].copy(),windows[:,4:].copy(),dict(rgb=sha(rgb),ordered_sha=sha(canonical(digests)))


def load_child(path,arm):
    receipts=verify()
    r=json.loads((path/'program.json').read_bytes())
    details=json.loads((path/'development.json').read_bytes())
    require(r['arm']==arm and r['preset']==SIZES[int(arm[0])],'intervention')
    size=r['preset']
    require(sha(canonical(r))==details['program_sha256'],'identity')
    st,manifest=get_stem(size)
    require(manifest['sha256']==r['parent']==receipts[size]['source_sha256'],'parent')
    require(r['proposer_version']==sha((ROOT/'family.py').read_bytes()),'algorithm')
    heads={}
    for i in set(r['tree'][2:]):
        filename='motion_%02d.f32'%i
        b=(path/filename).read_bytes()
        require(sha(b)==r['weights'][filename]==details['candidates'][str(i)]['sha256'],'released readout')
        heads[i]=np.frombuffer(b,'<f4').reshape(32,st.d+1)
    return st,r,details,heads


def score(arm,children,index,plan,folder,dest,replay):
    st,program,dev,heads=load_child(children/arm,arm)
    x,y,sample=captures(index,plan,folder)
    with tempfile.TemporaryDirectory() as td:
        selector=Selector(td)
        body=Native(td)
        require(program['selector']==selector.meta['source'],'HIA selector')
        events,z=observations(x)
        chosen=selector.choose(program['tree'],z)
        h=key(st,events.astype('f'),body)[:,-1]
        steps=len(x)*3*2
        require(body.report['pairs']==steps*st.layers*st.d,'physical count')
        normal=flow.decode(x[:,-1],readout(h,heads,chosen))
        mac=count(st,steps,len(x))
        require(mac%21==0 and mac+dev['dense_mac']<=21*10**12,'cap')
        # These additional comparisons are outside the successor inference invoice.
        p=old.MOTION/('motion_'+st.preset+'.f32')
        require(sha(p.read_bytes())==program['original'],'no update')
        initial=np.frombuffer(p.read_bytes(),'<f4').reshape(32,st.d+1)
        fixed=program['reset_tree'][2]
        a0=json.loads((children/(arm[0]+'0')/'program.json').read_bytes())
        require(a0['tree']==program['reset_tree'],'fixed search control')
        filename='motion_%02d.f32'%fixed
        data=(children/(arm[0]+'0')/filename).read_bytes()
        require(sha(data)==a0['weights'][filename]==dev['candidates'][str(fixed)]['sha256'],'reset')
        reset=np.frombuffer(data,'<f4').reshape(32,st.d+1)
        fixed_ids=np.full(len(x),fixed,int)
        explicit_ids=selector.choose(program['direct'],z)
        checks={
            'normal':normal,'persist':np.repeat(x[:,-1:],4,axis=1),
            'unchanged':flow.decode(x[:,-1],readout(h,{10:initial},np.full(len(x),10,int))),
            'reset':flow.decode(x[:,-1],readout(h,{fixed:reset},fixed_ids)),
            'explicit':flow.decode(x[:,-1],direct(events,np.full(len(x),10,int))),
            'external_search':flow.decode(x[:,-1],direct(events,explicit_ids)),
            'same_program_direct':flow.decode(x[:,-1],direct(events,chosen))}
        outcomes={k:flow.metrics(p,y,NAMES) for k,p in checks.items()}
        changed=(chosen!=fixed_ids).reshape(21,17)
        report=dict(arm=arm,program_sha256=dev['program_sha256'],sample=sample,physical=body.report,
                    selector=selector.meta,dense_mac=mac,development_mac=dev['dense_mac'],
                    extra_control_head_mac=2*len(x)*(st.d+1)*32,events=steps,windows=len(x),
                    outcomes=outcomes,decisions_per_capture={s:int(b.sum()) for s,b in zip(NAMES,changed,strict=True)},
                    changed=int(changed.sum()),choice_counts=np.bincount(chosen,minlength=16).tolist(),
                    action_sequence_sha256=sha(chosen.astype('u1').tobytes()))
        print(arm,report['changed'],{k:v['mse'] for k,v in outcomes.items()})
        freeze(dest/('evaluation_'+arm+'.json'),canonical(report),replay)


if __name__=='__main__':
    score(sys.argv[1],*map(Path,sys.argv[2:7]),sys.argv[7:]==['--check'])
