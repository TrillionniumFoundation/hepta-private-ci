"""Synthetic-only tests. Recompile HIA, decode actual artifacts, then intervene."""
from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib,json,subprocess,sys,time
import numpy as np
import PIL
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import grid_visual as g
import grid_visual_read as r

def sha(x):return hashlib.sha256(x).hexdigest()

def kernels(folder,deps):
    folder,deps=Path(folder).resolve(),Path(deps).resolve()
    assert sha((folder/'hia_q38.py').read_bytes())=='98a10bf13cff9c49918965a8fe41e3d10557f90dbf9053738b896b282af32268'
    assert sha((folder/'hia_q38.hepta').read_bytes())=='f2416a13149f9db2c482b11ef8094d6c8fdc9938be20255bb4297b12cea1c3f5'
    sys.path[:0]=[str(folder),str(deps)]
    import hia_q38 as h
    from hepta import hia_agent_assembly as a, hia_program_native as n
    assert Path(h.__file__).resolve().parent==folder
    assert all(Path(m.__file__).resolve().parent==deps/'hepta'for m in (a,n))
    assert n._implementation_hash()=='9b6605202e8cc906128ad3f68b8ed43ca815486de5002d9afdde536565070991'
    checked=a.assemble_program((folder/'hia_q38.hepta').read_text('ascii'))
    assert checked.sha256==h.CORE
    image=n.emit_program_machine(checked,foreign_buffer_exports=(('positive_affine_carry_q38',1<<20),))
    assert image.sha256=='4f56628e81245060583371ea22d89b1a02dd2aa9657207fecabb5fc69367fd2b'
    with TemporaryDirectory()as td:
        path=Path(td)/'color.so'
        n.compile_program_machine(image,program=checked,output=path,linker='ld')
        assert sha(path.read_bytes())==h.ELF
        return h.CarryNative(path),h.CarryAssembly(),dict(commit=h.UPSTREAM,elf=h.ELF,
            source=h.ASSEMBLY,program=h.CORE,compiler=image.implementation_sha256,object=image.sha256)

class Witness:
    def __init__(self,a,b):self.a=a;self.b=b;self.calls=0
    def step(self,x,w,r):
        y,c=self.a.step(x,w,r)
        assert (y,c)==self.b.step(x,w,r)
        for k,(a,b,u,v,d)in enumerate(w):
            assert u+v<=g.S and d==0
            assert y[k]*g.S+c[k]==u*x[a]+v*x[b]+r[k]
        self.calls+=1
        return y,c

def verify(code,deps):
    a,b,h=kernels(code,deps)
    meter=Witness(a,b)
    trials={};info=[];assets=[];frames=[];runtime=[]
    invalid=0
    for k in [True,False,-1,4,'0',None,1.0]:
        try:g.emit(k)
        except ValueError:invalid+=1
    assert invalid==7
    assert g.readback(None,None,None)==(-1,-1,-1)
    for i in range(4):
        t=time.perf_counter();x=g.emit(i,engine=meter);t1=time.perf_counter()
        got=g.readback(*x);t2=time.perf_counter()
        assert got==(i,i,i)
        assert g.emit(i)==x
        text,png,video=x
        assert r.read_text(text.upper())==-1
        assert r.read_text(text+b'!')==-1
        assert r.read_png(png+b'!')==-1 and r.read_png(video)==-1 and r.read_video(png)==-1
        f=r.decode(video);frames.append(f);assets.append(x)
        track=list(g.controls(i))
        analytic=[g.scene(k)for k in track]
        assert all(tuple(c[1])==g.PALETTE[i]for c in track)
        assert np.array_equal(r._png(png),analytic[7])
        assert h['program'] and len(set(sha(k.tobytes())for k in f))==16
        expected_max=0
        for j,control in enumerate(track):
            xphase=(1-(63/64)**j)/(1-(63/64)**15)
            expected_max=max(expected_max,abs(control[2]-52-216*xphase),abs(control[3]-125+248*xphase*(1-xphase)))
        assert expected_max<.002
        _,geom=r.inspect_video(video)
        mse=np.mean((np.asarray(analytic,float)-f)**2)
        info.append(dict(color=i,read=got,bytes=list(map(len,x)),sha256=list(map(sha,x)),motion=geom,
            unique_frames=16,max_coordinate_roundoff_pixels=expected_max,
            rgb_psnr_db=10*np.log10(255**2/mse)))
        runtime.append(dict(native_control_and_render_ms=(t1-t)*1000,readback_ms=(t2-t1)*1000))
    assert meter.calls==68
    def record(kind,pos,expected,seen):
        z=trials.setdefault(kind,dict(n=0,match=0,wrong_accepted=0,rejected=0,read=[]))
        z['n']+=1;z['match']+=int(expected==seen)
        z['rejected']+=int(seen==-1);z['wrong_accepted']+=int(seen!=-1 and expected!=seen)
        z['read'].append(seen)
    def video_test(kind,i,v):record(kind,i,i,r.read_video(v))
    def image_test(kind,i,p):record(kind,i,i,r.read_png(p))
    recode=[]
    for i in range(4):
        text,png,v=assets[i];t1,p1,v1=assets[(i+1)%4]
        f=frames[i];img=r._png(png)
        # Valid but wrong semantics are returned as their actual code, never as agreement.
        assert g.readback(t1,png,v)==((i+1)%4,i,i)
        assert g.readback(text,p1,v)==(i,(i+1)%4,i)
        assert g.readback(text,png,v1)==(i,i,(i+1)%4)
        record('forced_text',i,i,r.read_text(t1));image_test('forced_png',i,p1);video_test('forced_video',i,v1)
        record('constant_text',i,i,r.read_text(assets[0][0]))
        image_test('constant_png',i,assets[0][1]);video_test('constant_video',i,assets[0][2])
        image_test('flat_png',i,g.png(np.full_like(img,g.PALETTE[i])))
        image_test('coarse_png',i,g.png((img//8)*8))
        image_test('shifted_png',i,g.png(np.roll(img,39,axis=1)))
        image_test('low_light_png',i,g.png(np.rint(img*.45).astype('u1')))
        image_test('broken_png',i,png[:len(png)//2])
        video_test('truncated',i,v[:len(v)//2])
        video_test('still',i,g.movie(np.repeat(f[7:8],16,axis=0)))
        video_test('reverse',i,g.movie(f[::-1]))
        video_test('scramble',i,g.movie(f[np.random.default_rng(217).permutation(16)]))
        swap=f.copy();swap[7:9]=f[[8,7]]
        video_test('adjacent_swap',i,g.movie(swap))
        stall=f.copy();stall[13]=stall[12]
        video_test('adjacent_repeat',i,g.movie(stall))
        video_test('wrong_tempo',i,g.movie(f,fps=25))
        video_test('missing_last',i,g.movie(f[:-1]))
        flip=f.copy();flip[7]=frames[(i+1)%4][7]
        video_test('single_foreign_color',i,g.movie(flip))
        level=[g.scene((*c[:3],125.,0.))for c in g.controls(i)]
        video_test('no_vertical',i,g.movie(level))
        # One re-encode at each quality from decoded frames, not from clean sources.
        for crf in (24,38,51):
            rec=g.movie(f,crf=crf)
            video_test('second_crf_'+str(crf),i,rec)
            dy=r.decode(rec).astype(float)-f
            recode.append(dict(color=i,crf=crf,psnr_db=10*np.log10(255**2/np.mean(dy**2)),bytes=len(rec)))
        # A small content change that remains inside the tolerance is not forgery detection.
        shifted=f.copy();shifted[5:11]=np.roll(shifted[5:11],1,axis=2)
        video_test('one_pixel_local_change',i,g.movie(shifted))
    for key in ('forced_text','forced_png','forced_video'):
        assert trials[key]['wrong_accepted']==4
    for key in ('constant_text','constant_png','constant_video'):
        assert trials[key]['match']==1
    for key in ('flat_png','shifted_png','broken_png','truncated','still','reverse','scramble',
            'adjacent_swap','adjacent_repeat','wrong_tempo','missing_last','single_foreign_color','no_vertical'):
        assert trials[key]['rejected']==4,key
    return dict(profile='grid.visual.synthetic.v1',code_map=['blue','green','red','white'],
        software={'ffmpeg':subprocess.check_output(['ffmpeg','-version']).decode().splitlines()[0],
                  'numpy':np.__version__,'PIL':PIL.__version__},
        files={n:sha((HERE/n).read_bytes())for n in ['grid_visual.py','grid_visual_read.py','grid_visual_check.py']},
        invalid_event_rejected=invalid,hia=dict(**h,native_and_interpreter_calls_per_side=meter.calls,
        live_lanes=15*meter.calls,checked_lanes=20*meter.calls,host_and_native_byte_equal=True),
        outputs=info,paired_replacement_trials=12,tests=trials,recoding=recode,runtime_by_call_ms=runtime)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('run without optimization')
    print(json.dumps(verify(*sys.argv[1:]),indent=1,sort_keys=True))
