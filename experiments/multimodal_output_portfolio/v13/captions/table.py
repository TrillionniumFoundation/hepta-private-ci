"""Build feedback features and an isolated settlement table from actual delivery receipts."""
from pathlib import Path
import json
import re
import sys
import numpy as np
from voice import line, lexical

PARTS=('train','validate','test')
# Six features per block, with visual state, draft and voice available in that order.
def features(visual, draft, audio, which):
    _, movement, img, film = visual
    clean=line(draft[0])
    words=lexical(clean)
    counts=len(words)
    syntax=[' '.join(words).startswith(('a ','an ','the ')), any(w.endswith('ing') for w in words),
            any(w in {'collage','images','photos','pictures','frames','four','image'} for w in words)]
    x=[
        [movement, np.log1p(img[2][0]),np.log1p(film[2][0]),img[1][1],film[1][1],img[2][1]],
        [which,draft[1],draft[2],len(clean),counts,len(set(words))/max(counts,1)],
        [*syntax, len(clean)/max(counts,1), int(clean[-1:].isdigit()),draft[0].rstrip().endswith(('.','!','?'))],
        [audio[0][0],audio[1][0],audio[0][0]/max(counts,1),audio[1][0]/max(counts,1),
         audio[0][0]/max(1,audio[1][0]),which]
    ]
    return x

def read(root, filename, position):
    data=[json.loads(x) for x in (root/filename).read_text().splitlines()]
    mapping={r[position]:r for r in data}
    if len(mapping)!=len(data):
        raise ValueError('duplicate '+filename)
    return mapping

def build(root,partial=False):
    manifest=Path(__file__).with_name('manifest.jsonl').read_text().splitlines()[1:]
    visual=read(root,'visual.jsonl',0)
    speech=read(root,'voice.jsonl',0)
    captions=read(root,'captions.jsonl',1)
    judge=read(root,'judge.partial.jsonl' if partial else 'judge.jsonl',1)
    X,media,q,targets,info=[],[],[],[],[]
    for row in manifest:
        split,vid,_=json.loads(row)
        if partial and not all(vid in d for d in (visual,speech,captions,judge)):
            continue
        assert split==captions[vid][0]==judge[vid][0]
        _,_,im,mv=visual[vid]
        quality=np.array([[i[1],v[1]] for i in im for v in mv])
        sizes=[i[0]+v[0] for i in im for v in mv]
        inputs,audio,y=[],[],[]
        for z in range(2):
            draft,ac=captions[vid][z+2],speech[vid][z+1]
            inputs.append(features(visual[vid],draft,ac,z))
            audio.append([len(line(draft[0]).encode('utf-8'))+r[0] for r in ac])
            cos,f1=judge[vid][z+2]
            y.append([np.clip(cos,0,1),ac[0][1],ac[1][1],f1])
        X.append(inputs)
        media.append([sizes,np.asarray(audio).reshape(-1).tolist()+[0]*5])
        q.append(quality)
        targets.append(y)
        info.append([vid,split])
    if not partial:
        assert len(info)==len(visual)==len(speech)==len(captions)==len(judge)==384
        assert [r[1] for r in info]==['train']*192+['validate']*96+['test']*96
    media=np.asarray(media)
    return dict(ids=np.array(info),X=np.asarray(X,dtype=float),IV=np.asarray(q,dtype=float),
                visual_bytes=media[:,0], verbal_bytes=media[:,1,:4].reshape(-1,2,2),
                truth=np.asarray(targets,dtype=float))

if __name__=='__main__':
    root=Path(sys.argv[1])
    bank=build(root, '--partial' in sys.argv)
    np.savez_compressed(root/'table.npz',**bank)
    print({k:v.shape for k,v in bank.items()})
