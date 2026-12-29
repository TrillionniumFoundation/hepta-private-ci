"""Typed local route. One dense carrier, four isolated results, and no dispatch."""
from dataclasses import dataclass
import numpy as np
if __package__:
    from .fusion import Shared,bank,v1,v2,require,Q,Q24,VERSION,snap
    from .hia import Native,owner_output,recover
else:
    from fusion import Shared,bank,v1,v2,require,Q,Q24,VERSION,snap
    from hia import Native,owner_output,recover

ROLES = ('intent','motion1','motion2','memory')


class Refused(ValueError):
    pass


def accept(condition,note):
    if not condition:
        raise Refused(note)


@dataclass(frozen=True)
class Request:
    identity: str
    generation: int
    payload: dict


def signal(point):
    accept(type(point) is np.ndarray and point.shape==(128,6) and point.dtype in (np.float32,np.float64),
           'six axes of 128 complete samples')
    x = point.astype(float,copy=True)
    accept(np.isfinite(x).all(),'nonfinite sensor')
    # Envelope for a waist-worn, gravity-bearing device. This is not a learned OOD discriminator.
    accept(np.max(np.abs(x[:,:3]))<=8 and np.max(np.abs(x[:,3:]))<=20,'dynamic range')
    accept(.25<=np.linalg.norm(x[:,:3].mean(axis=0))<=1.75,'mean gravity')
    return x[None]


class Route:
    def __init__(self,size,models,drives,patch):
        self.shared = Shared(size,models,drives,patch)
        self.shared.naive = ()  # The interference control is not used for serving.
        self.native = Native()
        self.identity = self.shared.identity

    def envelope(self,**payload):
        return Request(self.identity,VERSION,payload)

    def prepare(self,request):
        accept(type(request) is Request and type(request.generation) is int and
               request.generation==VERSION and type(request.identity) is str and
               request.identity==self.identity,'binding')
        data = request.payload
        accept(type(data) is dict and 1<=len(data)<=4 and all(type(k) is str and k in ROLES for k in data),
               'role')
        enabled = np.array([[key in data for key in ROLES]],dtype=bool)
        flags = np.zeros((1,73),dtype='i4')
        if 'intent' in data:
            text = data['intent']
            accept(type(text) is str and 0<len(text)<=20000,'text')
            flags = self.shared.bank.encode([bank.tokens(text)])
            accept(flags.any(),'no lexical support')
        parts = [flags]
        for name,model in [('motion1',v1),('motion2',v2)]:
            if name in data:
                parts.append(model.codes(signal(data[name])))
            else:
                neutral = np.zeros((1,model.WIDTH-1),dtype='i4')
                neutral[:,0] = 16
                parts.append(neutral)
        addr = data.get('memory',0)
        accept(type(addr) is int and 0<=addr<733,'address outside frozen memory')
        fixed = self.shared.compile(*parts,np.array([addr]))
        return fixed,enabled

    def consume(self,request):
        # Only prepare() creates carriers. Never accept caller-supplied dense weights or vectors.
        fixed,enabled = self.prepare(request)
        values,memory,margin = self.shared.unpack(self.shared.affine(fixed))
        require(margin>0,'ambiguous memory level')
        words = self.native.read([snap(pair,k) for k,pair in enumerate(values)])
        # The gate controls disclosure; no label, confidence learning or action selection is involved.
        for j,w in enumerate(words):
            top = np.partition(w[0],-2)[-2:]
            if (int(top[1])-int(top[0]))/Q<=1.e-4 or (j==0 and top[1]/Q<=1.e-4):
                enabled[0,j] = False
        artifact = owner_output(words,memory,enabled)
        artifact.setflags(write=False)
        return artifact

    def submit(self,request):
        try:
            encoded = self.consume(request)
        except Refused as e:
            return dict(status='refused',reason=str(e),outputs={})
        values,memorized,allowed = recover(encoded)
        out = {}
        for j,field in enumerate(values):
            if allowed[0,j]:
                out[ROLES[j]] = int(field[0].argmax())+1
        if allowed[0,3]:
            out['memory'] = tuple(float(x) for x in memorized[0])
        return dict(status='candidate' if out else 'abstain',outputs=out)
