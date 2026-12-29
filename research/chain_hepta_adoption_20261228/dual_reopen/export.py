"""Export a fixed, label-free small panel and evaluate a NumPy FFT reference locally."""
import base64
from hashlib import sha256
import json
from pathlib import Path
import sys
import numpy as np

SOURCE=[
 'c7b2b5ee10ec0214de772a67273d55a1c23aa98d797b02f16c3c1a651ea5e8db',
 '9b53c0b9d588eacf09b7d3a4faae4b2a2e194970df6730f7df2a307940e281c9',
 '74dc831eb79370dca086610fe17c444937dde2be021dc359b3cb6ba1cdcf1317',
 '06b53742c7677dcfac0a47a5a1a776ab028f1f00e0da02f1bca8d00a7d9a21fb']


def check(ok,why):
    if not ok:
        raise ValueError(why)


def sha(data):
    return sha256(data).hexdigest()


def design(z):
    rows=np.moveaxis(z.astype(np.float64),1,2)
    means=rows.mean(axis=2)
    centered=rows-means[...,None]
    spread=np.sqrt((centered*centered).mean(axis=2))
    gradient=np.sqrt(np.square(np.diff(rows,axis=2)).mean(axis=2))
    lag=(centered[:,:,1:]*centered[:,:,:-1]).mean(axis=2)
    power=np.square(np.abs(np.fft.rfft(centered,axis=2)))
    bands=[np.sqrt(2*power[:,:,i:j].sum(axis=2))/125 for i,j in
           ((1,2),(2,4),(4,8),(8,16),(16,32),(32,63))]
    left,right=np.triu_indices(9,k=1)
    covariance=(centered[:,left,:]*centered[:,right,:]).mean(axis=2)
    return np.hstack([means,spread,rows.min(axis=2),rows.max(axis=2),gradient,lag,*bands,covariance])


def main(path,model,dest):
    with np.load(path,allow_pickle=False) as z:
        x,y,g,k=[np.ascontiguousarray(z[key],dtype=kind) for key,kind in
                 [('x','<f4'),('y','<i8'),('g','<i8'),('k','<i8')]]
    check([sha(v.tobytes())for v in (x,y,g,k)]==SOURCE,'original array identity')
    check(x.shape==(9120,125,9) and y.shape==g.shape==k.shape==(9120,), 'shapes')
    label,person,segment=np.unravel_index(np.arange(len(y)),(19,8,60))
    check(np.array_equal(label,y) and np.array_equal(person+1,g) and np.array_equal(segment+1,k),
          'class, person and segment order')
    fold=np.flatnonzero((g-1)//2==2)
    fold_hash=sha(x[fold].tobytes())
    check(fold_hash=='deb106549429f9204541c31fd51833f540b1ea8857ddb6a328147117a3322382',
          'P319 held inputs')
    selected=fold[::120]
    check(np.array_equal(y[selected],np.arange(19)) and np.all(g[selected]==5) and
          np.all(k[selected]==1) and np.array_equal(selected,np.arange(19)*480+240),'first of each class')
    chosen=x[selected]
    raw=chosen.tobytes()
    body=model.read_bytes()
    check(len(body)==11164 and sha(body)=='ec29ebe0b4f0bb0bf7c5f7689ee561a01bac8209c7cf00c457ed247e49a04b5d','P319 model')
    head=np.frombuffer(body[:144],dtype='<f8').reshape(2,9)
    w=np.frombuffer(body[144:],dtype='<f4').astype('<f8')
    expanded=sha(body[:144]+w.tobytes())
    check(expanded=='5ddc5c4b90f03ca25e173fe5d10bb4fccaf03b49944d72cef8858efe4622ad84','P319 widened')
    norm=(np.clip((chosen.astype(np.float64)-head[0])/head[1],-5,5)/5).astype('<f4')
    f=design(norm)
    scores=(f@w[:-19].reshape(144,19)+w[-19:]).astype('<f8')
    check(f.shape==(19,144) and np.isfinite(scores).all(),'FFT comparator')
    result=dict(export=sha(Path(__file__).read_bytes()),arrays=SOURCE,fold=fold_hash,
                indices=selected.tolist(),labels=y[selected].tolist(),part_bytes=[65536,len(raw)-65536],
                panel=sha(raw),parts=[sha(raw[:65536]),sha(raw[65536:])],
                rows=[sha(v.tobytes())for v in chosen],reverse=sha(chosen[::-1].tobytes()),
                packed=sha(body),expanded=expanded,norm=sha(norm.tobytes()),features=sha(f.astype('<f8').tobytes()),
                scores=sha(scores.tobytes()),pred=scores.argmax(axis=1).tolist(),
                f64=base64.b64encode(scores.tobytes()).decode('ascii'))
    dest.mkdir(mode=0o700)
    (dest/'panel.f32').write_bytes(raw)
    (dest/'export.json').write_text(json.dumps(result,sort_keys=True,separators=(',',':'))+'\n')
    check((dest/'panel.f32').read_bytes()==raw,'reopened')
    for name in ('panel.f32','export.json'):
        print(sha((dest/name).read_bytes()),name)


if __name__=='__main__':
    main(*map(Path,sys.argv[1:]))
