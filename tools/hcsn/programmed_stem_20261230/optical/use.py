"""Use frozen optical field values; do not fit. Support rows are read without labels."""
from transfer import *

def load(kind,data,weights):
    check(kind in ("literal","inherited"))
    check(identity()==json.loads((HERE/"LOCK.json").read_text()))
    reference=json.loads((HERE/"RESULTS.json").read_text())
    evidence=reference["fields"][kind+"_clock"]
    raw=(data/"optdigits.tra").read_bytes()
    check(digest(raw)==reference["data_sha256"][0])
    keys=embed(sensor(raw,3823),"clock")
    parent=PenHead.load(weights/("paired_literal.npz" if kind=="literal" else "paired.npz"))
    check(parent.digest()==reference['reads'][kind]['source'])
    pts,_=recover(parent)
    images,y=rasterize(pts,parent.labels)
    c=embed(images,"clock")
    check(fingerprint(keys,c,y)==evidence['key_fingerprint'])
    saved=(HERE/"weights"/(kind+".f32")).read_bytes()
    check(len(saved)==3823*10*4 and digest(saved)==evidence['field_sha256'])
    field=np.frombuffer(saved,'<f4').reshape(3823,10)
    check(np.isfinite(field).all() and abs(field.sum(1)-1).max()<1e-6)
    return c,y,keys,field


def apply(bank,images):
    c,y,x,field=bank
    check(images.ndim==3 and images.shape[1:]==(8,8) and len(images)>0)
    check(np.isfinite(images).all() and images.min()>=0 and images.max()<=16)
    return readout(embed(images,"clock"),c,y,x,field,field)[2]


def replay(data,weights):
    reference=json.loads((HERE/"RESULTS.json").read_text())
    raw=(data/"optdigits.tes").read_bytes()
    check(digest(raw)==reference['data_sha256'][1])
    x=sensor(raw,1797)
    out={}
    for kind in ("literal","inherited"):
        bank=load(kind,data,weights)
        s=apply(bank,x)
        check(np.max(abs(s.sum(1)-1))<1e-6)
        pred=s.argmax(1)
        h=digest(pred.astype('u1').tobytes())
        check(h==reference['arms'][kind+'_clock_graph']['predictions'])
        out[kind]=dict(predictions=h,accepted=len(pred),target_labels_read=0)
    return out

if __name__=='__main__':
    print(json.dumps(replay(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
