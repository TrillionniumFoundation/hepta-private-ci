"""Artifact-only verifier: no generator import, labels, filenames or lookup hashes."""
import io,json,subprocess,struct
import numpy as np
from PIL import Image

def read_text(t):
    if type(t) is not bytes or len(t)>12:return -1
    return {b'blue\n':0,b'green\n':1,b'red\n':2,b'white\n':3}.get(t,-1)

def _color(x):
    # Independent coarse hue and shape constraints. No lookup by palette/geometry hash.
    if x.shape!=(192,320,3)or x.dtype!=np.uint8:raise ValueError('shape')
    y=x.astype(np.int16)
    lo=y.min(axis=-1);hi=y.max(axis=-1)
    fg=((hi>99)&(hi-lo>43))|((lo>86)&(hi-lo<40))
    rows,cols=np.nonzero(fg)
    if not 3600<=len(rows)<=6000:raise ValueError('support')
    cy,cx=rows.mean()+.5,cols.mean()+.5
    r2=(rows+.5-cy)**2+(cols+.5-cx)**2
    if not 570<=r2.mean()<=1010 or np.mean(r2>44**2)>.012:raise ValueError('not a sphere')
    pixels=y[fg]
    if np.std(pixels.max(axis=1))<18:raise ValueError('flat foreground')
    if np.std(y[:,:,2][~fg])<5:raise ValueError('flat background')
    ratios=np.sort(pixels,axis=1)
    white=ratios[:,2]-ratios[:,0]<40
    strong=ratios[:,2]-ratios[:,1]>29
    winner=np.argmax(pixels,axis=1)
    votes=[np.mean(strong&(winner==k))for k in (2,1,0)]+[np.mean(white)]
    if max(votes)<.83:raise ValueError('uncertain hue')
    return int(np.argmax(votes)),float(cx),float(cy)

def _png(p):
    if type(p)is not bytes or not 50<=len(p)<=700000:raise ValueError('size')
    if p[:8]!=b'\x89PNG\r\n\x1a\n'or p[12:16]!=b'IHDR' or p[-12:]!=b'\0\0\0\0IEND\xaeB\x60\x82':raise ValueError('PNG only')
    if struct.unpack('>II',p[16:24])!=(320,192):raise ValueError('geometry')
    with Image.open(io.BytesIO(p),formats=('PNG',))as im:
        if im.mode!='RGB'or im.n_frames!=1:raise ValueError('RGB required')
        im.verify()
    with Image.open(io.BytesIO(p),formats=('PNG',))as im:return np.asarray(im)

def decode(v):
    if type(v)is not bytes or not 400<=len(v)<=2_000_000 or v[4:8]!=b'ftyp':raise ValueError('MP4 only')
    def invoke(args):
        return subprocess.run(args,input=v,capture_output=True,timeout=8,check=True).stdout
    before=['-v','error','-max_alloc','16777216','-protocol_whitelist','pipe',
            '-f','mov','-enable_drefs','0','-use_absolute_path','0','-threads','1']
    info=invoke(['ffprobe',*before,'-show_entries','stream=width,height,codec_name,codec_type,avg_frame_rate',
                 '-of','json','-i','pipe:0'])
    streams=json.loads(info)['streams']
    if len(streams)!=1:raise ValueError('one video only')
    s=streams[0]
    if (s['codec_name'],s['codec_type'],s['width'],s['height'])!=('h264','video',320,192):raise ValueError('codec')
    first,d=map(int,s['avg_frame_rate'].split('/'))
    if d<=0 or first!=20*d:raise ValueError('rate')
    # Require the presentation timestamp of every decoded image, not just a duration.
    clock=invoke(['ffprobe',*before,'-read_intervals','%+#17','-show_entries','frame=best_effort_timestamp_time',
                  '-of','json','-i','pipe:0'])
    times=[float(e['best_effort_timestamp_time'])for e in json.loads(clock)['frames']]
    if len(times)!=16 or not all(abs(x-.05*j)<.0001 for j,x in enumerate(times)):raise ValueError('clock')
    raw=invoke(['ffmpeg','-nostdin','-xerror',*before,'-i','pipe:0','-an','-sn','-dn','-frames:v','17',
                '-threads','1','-fps_mode','passthrough','-pix_fmt','rgb24','-f','rawvideo','pipe:1'])
    return np.frombuffer(raw,dtype='u1').reshape(16,192,320,3)

def read_png(p):
    try:
        code,x,y=_color(_png(p))
        return code if (147<x<173 and 54<y<76) else -1
    except (OSError,ValueError,RuntimeError,KeyError,TypeError,IndexError,ZeroDivisionError,SyntaxError,struct.error):return -1

def inspect_video(v):
    records=[_color(x)for x in decode(v)]
    ids,x,y=map(np.array,zip(*records))
    if np.any(ids!=ids[0]):raise ValueError('color switch')
    dx=np.diff(x)
    if not (abs(x[0]-52)<=5 and abs(x[-1]-268)<=5 and 9<dx.min()and dx.max()<21):
        raise ValueError('stopped / reversed / changed order')
    # An independently specified parabola, fitted neither to files nor to color.
    arc=63+62*((x-160)/108)**2
    err=float(max(abs(y-arc)))
    if err>5 or not 6<=np.argmin(y)<=9:raise ValueError('arc')
    return int(ids[0]),dict(min_dx=float(dx.min()),max_dx=float(dx.max()),max_arc_error=err)

def read_video(v):
    try:return inspect_video(v)[0]
    except (OSError,ValueError,RuntimeError,KeyError,TypeError,IndexError,ZeroDivisionError,subprocess.SubprocessError):return -1

def readback(t,p,v):
    return read_text(t),read_png(p),read_video(v)
