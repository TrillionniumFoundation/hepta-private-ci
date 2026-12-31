"""Four semantic codes → plain English, a rendered PNG and a real 16 frame MP4.

No input media, user files, external links, microphone or display are needed.
FFmpeg (system installation) is used only to encode RGB frames.
"""
import io,subprocess
import numpy as np
from PIL import Image
from grid_visual_read import readback

W,H,N,FPS=320,192,16,20
Q,S=1<<24,1<<38
WORDS=(b'blue\n',b'green\n',b'red\n',b'white\n')
PALETTE=((34,118,254),(27,206,113),(249,54,62),(243,246,251))
RHO=63*S//64
SQUARE=RHO*RHO//S
# x holds one-hot code, clock drive, previous 20 outputs and 7 zero cells.
# HIA performs a 2x2 reduction per channel. The result is RGB / 1024.
ROWS=((4,5,S-RHO,RHO,0),(4,6,S-SQUARE,SQUARE,0))+tuple(
    (k,k+1,PALETTE[k][c]*S//512,PALETTE[k+1][c]*S//512,0)
    for c in range(3) for k in (0,2))+tuple(
    (7+2*c,8+2*c,S//2,S//2,0)for c in range(3))+tuple(
    (i,i,S,0,0)for i in range(4))+((0,0,0,0,0),)*5

def _validate(index):
    if type(index)is not int or not 0<=index<4:raise ValueError('literal 0..3')

def controls(index,engine=None):
    _validate(index)
    one=[Q*int(index==i)for i in range(4)]
    old=carry=(0,)*20
    for j in range(-1,N):
        x=one+[Q*int(j>0)]+list(old)+[0]*7
        if engine is None:
            y,carry=zip(*(divmod(u*x[a]+v*x[b]+r,S)
                          for (a,b,u,v,_),r in zip(ROWS,carry)))
        else:y,carry=engine.step(x,ROWS,carry)
        old=y
        if j<0:continue
        if sorted(y[11:15])!=[0,0,0,Q]:raise ValueError('semantic register')
        # u = 1-rho^j, v = 1-rho^(2j), span = 1-rho^(N-1).
        # 4(v-(2-span)u)/span^2 gives the height of the arc.
        u,v=y[0]/Q,y[1]/Q
        span=1-(RHO/S)**(N-1)
        t=u/span
        h=4*(v-(2-span)*u)/(span*span)
        rgb=tuple(int(k*1024//Q)for k in y[8:11])
        if not (-1e-4<=h<=1.0001 and -1e-4<=t<=1.0001 and max(rgb)<=255):raise ValueError('controls')
        yield (list(y[11:15]).index(Q),rgb,52+216*t,125-62*h,h)

# The backdrop has no class-dependent geometry. Subpixel contours are analytic.
X,Y=np.meshgrid(np.arange(W,dtype='f4')+.5,np.arange(H,dtype='f4')+.5)
def _mix(a,b,q):return a+(b-a)*np.clip(q,0.,1.)[...,None]
def _rgb(*v):return np.array(v,'f4')
def _backdrop():
    light=np.exp(-((X-147)/145)**2-((Y-49)/106)**2)
    base=_mix(_rgb(5,10,19),_rgb(31,50,76),light)
    line=132+.0010*(X-160)**2
    floor=np.exp(-np.maximum(Y-line,0.)/42)
    base=_mix(base,_rgb(10,18,30)+floor[...,None]*_rgb(12,20,27),Y-line+.8)
    base=_mix(base,_rgb(50,70,90),.42*np.exp(-((Y-line)/1.3)**2))
    # Fine orbit traces and sparse stars.
    for k in (0,1):
        r=np.sqrt(((X-164)/(169-18*k))**2+((Y-120)/(108-20*k))**2)
        base=_mix(base,_rgb(88,107,129),.25*np.exp(-((r-1)*160)**2)*(Y<line))
    stars=np.random.default_rng(2991)
    for u,v,r in zip(stars.integers(8,W-8,44),stars.integers(7,114,44),stars.uniform(.37,1.0,44)):
        base[v,u]=_rgb(64,83,111)*r
    # Small guide posts are dim and equally spaced in horizontal distance.
    for i in range(13):
        p=i/12.
        cx,cy=52+216*p,125-248*p*(1-p)
        d=np.hypot(X-cx,Y-cy)
        base=_mix(base,_rgb(68,88,106),np.maximum(0,1.5-d))
    for x in (52,268):
        r=np.hypot((X-x)/36,(Y-166)/5.2)
        base=_mix(base,_rgb(55,75,97),np.exp(-((r-1)*7)**2))
        base=_mix(base,_rgb(53,66,90),.70*np.exp(-((r-.72)*9)**2))
    return base
BACKGROUND=_backdrop()

def scene(control):
    _,rgb,cx,cy,h=control
    color=np.asarray(rgb,'f4')
    # Shadow, reflected light and a faint halo under an elevated sphere.
    dx=X-cx;dy=Y-cy
    foot=np.exp(-((dx-6)/(39+11*h))**2-((Y-166)/(4.3+1.8*h))**2)
    base=_mix(BACKGROUND,_rgb(1,4,9),(.88-.40*h)*foot)
    edge=np.exp(-(dx/49)**2-((Y-172)/6.4)**2)
    base+=edge[...,None]*color*(.13-.075*h)
    base+=np.exp(-(dx*dx+dy*dy)/2150)[...,None]*color*.084
    # Analytic unit-sphere normals. Broad key light and two soft reflections.
    nx=dx/40.;ny=dy/40.
    r2=nx**2+ny**2
    nz=np.sqrt(np.maximum(0.,1.-r2))
    key=np.clip(-.45*nx-.67*ny+.588*nz,0,1)
    factor=.42+.65*key**.84+.16*nz
    rim=(1-nz)**2
    material=color*factor[...,None]
    material+=_rgb(63,82,106)*(rim*(.76+.24*ny))[...,None]
    soft=np.exp(-((nx+.35)/.46)**2-((ny+.51)/.28)**2)
    material+=soft[...,None]*_rgb(28,33,39)
    sx=.87*(nx+.37)-.49*(ny+.53)
    sy=.49*(nx+.37)+.87*(ny+.53)
    band=np.exp(-(sx/.24)**4-(sy/.072)**2)
    material=_mix(material,_rgb(249,252,255),band*.78)
    reflected=np.exp(-((ny-.76+.24*nx*nx)/.066)**2)*np.exp(-((nx-.03)/.60)**2)
    material+=reflected[...,None]*_rgb(29,42,58)
    pixels=_mix(base,material,np.clip((1.-np.sqrt(r2))*40+.50,0,1))
    return np.rint(np.clip(pixels,0,255)).astype('u1')

def png(frame):
    buf=io.BytesIO()
    Image.fromarray(frame).save(buf,format='PNG',compress_level=6)
    return buf.getvalue()

def movie(frames,*,crf=17,fps=FPS):
    x=np.asarray(frames)
    if x.dtype!='u1'or x.ndim!=4 or x.shape[1:]!=(H,W,3)or not 1<=len(x)<=32:
        raise ValueError('RGB frame shape')
    cmd=['ffmpeg','-nostdin','-loglevel','error','-f','rawvideo','-pix_fmt','rgb24',
         '-video_size','320x192','-framerate',str(fps),'-i','pipe:0','-an','-map_metadata','-1',
         '-c:v','libx264','-preset','veryfast','-crf',str(crf),'-pix_fmt','yuv420p','-g','16',
         '-bf','0','-threads','1','-fflags','+bitexact','-flags:v','+bitexact',
         '-movflags','empty_moov+frag_keyframe+default_base_moof','-f','mp4','pipe:1']
    return subprocess.run(cmd,input=x.tobytes(),capture_output=True,timeout=15,check=True).stdout

def emit(index:int,*,engine=None):
    """Byte tuple (English UTF-8, RGB PNG, standalone H.264 MP4)."""
    trace=list(controls(index,engine))
    if len(set((z[0],z[1])for z in trace))!=1:raise ValueError('unstable color')
    frames=[scene(z)for z in trace]
    return WORDS[trace[0][0]],png(frames[7]),movie(frames)
