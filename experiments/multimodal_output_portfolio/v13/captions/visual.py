"""Independent poster and silent six-frame preview options with decoder-side scores."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import sys

import av
import numpy as np
from PIL import Image
from decode import read_frames

WIDTH = (48,128,256)


def value(actual, ref):
    """Bounded full-reference reconstruction quality with no fit or caption labels."""
    rms = np.sqrt(np.mean((np.asarray(actual, dtype=np.float32)-ref)**2))
    return round(float(np.exp(-rms/40)), 7)


def poster(frame, level):
    res = WIDTH[level]
    buf = BytesIO()
    Image.fromarray(frame).resize((res,res)).save(buf, 'JPEG', quality=(30,60,90)[level])
    data = buf.getvalue()
    with Image.open(BytesIO(data)) as img:
        q = value(img.convert('RGB').resize((256,256)),frame)
    return data,q


def motion(frames,level):
    width = WIDTH[level]
    buf=BytesIO()
    with av.open(buf,'w',format='mp4') as target:
        st=target.add_stream('libx264',rate=2)
        st.width=st.height=width
        st.pix_fmt='yuv420p'
        st.thread_count=1
        st.options={'preset':'veryfast', 'crf':str((42,31,22)[level]), 'threads':'1'}
        for a in frames:
            pic = av.VideoFrame.from_image(Image.fromarray(a).resize((width,width)))
            for packet in st.encode(pic):
                target.mux(packet)
        for packet in st.encode(None):
            target.mux(packet)
    data=buf.getvalue()
    with av.open(BytesIO(data),'r') as src:
        src.streams.video[0].thread_count=1
        read=[]
        for i,frame in enumerate(src.decode(video=0)):
            assert abs(frame.time-i*.5)<1e-6
            read.append(np.asarray(frame.to_image().resize((256,256))))
    assert len(read)==6
    return data,value(read,frames)


def receipt(record):
    data,q = record
    return [len(data),q,sha256(data).hexdigest()]


def case(path):
    frames = read_frames(path)
    motion_energy = float(np.abs(np.diff(frames.astype('f'),axis=0)).mean()/255)
    return [round(motion_energy,7), [receipt(poster(frames[3],l)) for l in range(3)],
            [receipt(motion(frames,l)) for l in range(3)]]


def run(root):
    mf = (root/'raw/manifest.jsonl').read_text().splitlines()[1:]
    path=root/'visual.jsonl'
    done={json.loads(s)[0] for s in path.read_text().splitlines()} if path.exists() else set()
    with path.open('a') as out:
        for i,line in enumerate(mf):
            part,vid,digest=json.loads(line)
            if vid in done:
                continue
            src=root/'raw'/(vid+'.mp4')
            if sha256(src.read_bytes()).hexdigest()!=digest:
                raise ValueError(vid)
            print(json.dumps([vid,*case(src)],separators=(',',':')),file=out,flush=True)


if __name__=='__main__':
    run(Path(sys.argv[1]))
