"""Offline HCSN advisory demo for the fixed 2026-12-28 F32 checkpoints.

All numerical operations use NumPy. No repository, framework, service or GPU.
"""
import argparse
from hashlib import sha256
from io import BytesIO
import json
import math
from pathlib import Path
import re
import sys

import numpy as np


# SHA-256 of model manifest, drive manifest, and the exact NPY factor file.
PINS = {
    '0.1B': ('bb307e26b71aea479d9a191ad026d41e551d2d4a878eb94d1ebcfff2562636ae',
             'e61422e3eba29f1780dbddf0890522f90811d876a803ded4efe75cf68edf7861',
             '27eeaf476d360bcbb6432dd28b58e19a3875b183c5a457e2068f58f8e3d7a8b1'),
    '0.5B': ('d28185f4e1324b7e029e47f9ee3a74fb46e6d79cef5dcabaf76d126deca7d527',
             'cb2c515250ed8705c5532109b994f1767005dc151f170ad4e851f66fe9aff8c8',
             'ecc9561cd25646f9a29bf05bbc6fbdeb18a81ebb1a1925cf8e64ce84911c7cd2'),
    '1B':   ('e80302402571870144f07a384b2a02f950200b323f6460ea71a036df788505f9',
             'ce041e3aad76c89d3f147b5d6e5a8eb6516ce66b4389fea042097f1cd610de0e',
             'e3b1ac9750f6a17a3ad26950c3484fdba72e9db4708da520c7d9e9e7d3e07465'),
}
HEADS = ('PERC','MEM','PRED','CTRL','VERIFY','ACT','LEARN')
MODES = ('first','all','base')
DOMAINS = ('abstain','banking','dining','vehicle_or_commute','travel')
VALUES = np.array([-6.,-3.,0.,.5,1.,1.5,2.],dtype='<f4')
CONTRAST = .7285917876150405
DEMO = [
    dict(outcome=[1,-1,0,0],fee=[.1,.2,.5,.3],legal=[1,1,0,0]),
    dict(outcome=[1,0,1,0],fee=[.4,.6,.1,.2],legal=[1,0,1,0]),
    dict(outcome=[0,0,-1,1],fee=[.9,.9,.9,.1],legal=[0,0,0,1]),
    dict(outcome=[-1,0,0,0],fee=[0.,0.,0.,0.],legal=[0,0,0,0]),
]


def require(ok,message):
    if not ok:
        raise ValueError(message)


def pinned(path,expected):
    raw = path.read_bytes()
    require(sha256(raw).hexdigest()==expected,f'file mismatch: {path.name}')
    return raw


def hash_array(a):
    return sha256(np.ascontiguousarray(a)).hexdigest()


def check_f32(a,shape):
    require(a.shape==shape and a.dtype==np.dtype('<f4') and np.isfinite(a).all(),
            'invalid F32 tensor')


def event_features(rows):
    require(isinstance(rows,list) and 0<len(rows)<=4096,'expect 1..4096 event records')
    fields = ('outcome','fee','legal')
    for r in rows:
        require(type(r) is dict and set(r)==set(fields),'event fields: outcome, fee, legal')
        for key in fields:
            z = r[key]
            require(type(z) is list and len(z)==4 and all(type(x) in (int,float) for x in z),
                    f'{key} needs four numbers')
    observed,fees,legal = [np.array([r[key] for r in rows],dtype=float) for key in fields]
    require(np.isin(observed,[-1,0,1]).all() and np.isin(legal,[0,1]).all()
            and ((fees>=0)&(fees<=1)).all(),'event outside supported range')
    return encode(np.column_stack((observed,abs(observed),fees,legal))[None].astype('<f4'))


def encode(features):
    return np.concatenate((features,np.sqrt(1-features*features)),axis=-1)


def dct_modes(width,ids):
    """Rows of the transposed orthonormal DCT-II synthesis matrix."""
    pos = np.arange(width)
    modes = np.asarray(ids,dtype=int)[:,None]
    matrix = np.cos((math.pi/width)*(pos+.5)*modes)*math.sqrt(2./width)
    matrix[((2*pos+1)*modes)%(2*width)==width] = 0
    return matrix


def renewal(drive,clock,old=None):
    """Solve the pinned triangular two-state flow over a sequence."""
    depth = np.maximum(.825-drive,0.)
    expz = np.exp(-depth)
    gap = -np.expm1(-depth)
    call = np.clip(gap**2*((469/2474)*(2+expz)+(2944/11133)*(3+2*expz+expz*expz))
                   +(640/3711)*(depth*expz**4-gap),0,1)
    put = np.clip((1+3*depth)*np.exp(-3*depth),0,1)
    hit = np.where(drive<=.825,(.625+.5*depth)*expz*expz,
                   1-.375*np.exp(2*np.minimum(.825-drive,0)))
    lag = .05+.95/(1+np.exp(-clock))
    rate = .5+hit
    target_ready = .5/rate
    target_boundary = (3*call+9*put+4*target_ready*hit)/16
    decay = np.exp(-.75*lag)
    relax = np.exp(-rate*lag)
    diff = (rate-.75)*lag
    small = np.abs(diff)<1.e-4
    ratio = np.where(small,1+diff*(-.5+diff*(1/6-diff/24)),
                     -np.expm1(-diff)/np.where(small,1.,diff))
    mix = .1875*hit*lag*decay*ratio
    add = -np.expm1(-.75*lag)*target_boundary-mix*target_ready
    add_ready = -np.expm1(-rate*lag)*target_ready
    if old is None:
        b = u = np.full_like(drive[:,0],.5)
    else:
        b,u = old
    out = np.empty_like(drive)
    for j in range(drive.shape[1]):
        b,u = decay[:,j]*b+mix[:,j]*u+add[:,j],relax[:,j]*u+add_ready[:,j]
        out[:,j] = b
    require(((out>=0)&(out<=1)).all() and ((u>=0)&(u<=1)).all(),'invalid recurrent state')
    return 6*(out-.375),np.stack((b,u))


def levels():
    v = np.array([-1.,-.5,0.,.25,.5,.75,1.],dtype='<f4')*.4
    v = v.astype(float).reshape(-1,1,1)
    def step(dt):
        clk = np.full_like(v,math.log((dt-.05)/(1-dt)))
        return .5*(renewal(v,clk)[0]-renewal(-v,clk)[0]).ravel()/CONTRAST
    return .9*step(.91)+.1*step(.135)


def normalize(h):
    return h/np.sqrt(np.mean(h*h,axis=-1,keepdims=True)+1.e-6)


def proposals(heads,legal):
    scores = np.where((legal==1)&(heads['VERIFY']>0),heads['ACT'],-np.inf)
    return np.argmax(np.concatenate((np.zeros_like(scores[...,:1]),scores),axis=-1),axis=-1)


class Model:
    """Load one tensor at a time. Only requested drive layers are modified in RAM."""
    def __init__(self,models,edits,size,mode='first'):
        require(mode in MODES and size in PINS,'unknown size or mode')
        self.mode = mode
        self.size = size
        self.root = Path(models)/size
        parent,drive,fp = PINS[size]
        data = json.loads(pinned(self.root/'manifest.json',parent))
        self.counts = data['counts']
        self.tensors = {t['name']:t for t in data['tensors']}
        self.width = d = data['metadata']['config']['width']
        self.layers = data['metadata']['config']['layers']
        self.identity = dict(size=size,mode=mode,parent=parent,drive=None if mode=='base' else drive)
        self.edited = {}
        self.vocab = []
        self.used = set()
        self.modified = set()
        if mode=='base':
            return
        path = Path(edits)/'drive'/size
        body = json.loads(pinned(path/'body.json',drive))
        factors = np.load(BytesIO(pinned(path/'factors.npy',fp)),allow_pickle=False)
        require(body['parent']==parent and body['preset']==size and body['width']==d
                and body['layers']==self.layers and len(body['edited'])==self.layers,
                'incompatible model or edit count')
        check_f32(factors,(4,d))
        require(hash_array(factors)==body['factors_sha256'],'factor payload mismatch')
        self.factors = factors
        self.edited = {r['block']:r for r in body['edited'][:1 if mode=='first' else self.layers]}
        self.vocab = body['vocabulary']
        self.lexicon_digest = body['lexicon_sha256']

    def tensor(self,name):
        spec = self.tensors[name]
        vector = np.empty(spec['numel'],dtype='<f4')
        cursor = 0
        for chunk in spec['chunks']:
            payload = pinned(self.root/chunk['file'],chunk['sha256'])
            require(len(payload)==chunk['file_bytes'] and chunk['offset']==cursor,'bad chunk layout')
            block = np.load(BytesIO(payload),allow_pickle=False)
            n = chunk['count']
            check_f32(block,(n,))
            vector[cursor:cursor+n] = block
            cursor += n
        require(cursor==len(vector) and hash_array(vector)==spec['payload_sha256'],name)
        self.used.add(name)
        value = vector.reshape(spec['shape'])
        if name in self.edited:
            entry = self.edited[name]
            require(entry['pre']==spec['payload_sha256'],'parent drive mismatch')
            changed = 0
            for start in range(0,len(value),64):
                stop = min(start+64,len(value))
                j = np.arange(start,stop)
                v = value[start:stop]
                delta = self.factors[(j//2)%4]*(1-2*(j%2)).astype('<f4')[:,None]
                revised = v+delta
                changed += int(np.count_nonzero(v!=revised))
                v[:] = revised
            require(hash_array(value)==entry['post'] and changed==entry['changed'],'edited drive mismatch')
            self.modified.add(name)
        return value

    def affine(self,x,name):
        w = self.tensor(name+'.weight')
        y = x.reshape(-1,x.shape[-1])@w.T+self.tensor(name+'.bias')
        return y.reshape(*x.shape[:-1],len(w))

    def forward(self,x,previous=None,address=None):
        require(x.ndim==3 and x.shape[-1]==32 and min(x.shape)>0 and x.dtype==np.float32
                and (abs(x)<=1).all(),'invalid features')
        if previous is not None:
            check_f32(previous,(self.layers,2,len(x),self.width))
            require(((previous>=0)&(previous<=1)).all(),'state outside [0,1]')
        self.used.clear()
        self.modified.clear()
        h = self.affine(x,'input_projection')
        if address is not None:
            h += address
        terminal = np.empty((self.layers,2,len(x),self.width),dtype='<f4')
        for layer in range(self.layers):
            name = f'blocks.{layer}.'
            z = normalize(h)
            drive = self.affine(z,name+'drive')
            clock = self.affine(z,name+'time')
            value,terminal[layer] = renewal(drive,clock,None if previous is None else previous[layer])
            gate = self.affine(z,name+'gate')
            delta = self.affine(value/(1+np.exp(-gate)),name+'out')
            h += (self.layers**-.5)*delta
        heads = {k:self.affine(h,'heads.'+k) for k in HEADS}
        require(self.used==set(self.tensors) and self.modified==set(self.edited),'incomplete forward')
        require(all(np.isfinite(a).all() for a in heads.values()),'invalid readout')
        return h,heads,terminal

    def receipt(self):
        return dict(**self.identity,tensors=len(self.used),drive_matrices=len(self.modified),
            parameters=self.counts['parameter_scalars'],chunks=self.counts['chunks'],
            edited_scalars=sum(v['changed'] for v in self.edited.values()))


    def decode(self,ids):
        """Read four stored coefficients per phrase through the edited drive."""
        require(self.mode!='base','a phrase probe requires installed edits')
        d = self.width
        ids = np.asarray(ids,dtype=int)
        require(ids.ndim==1 and len(ids)>0 and np.all((ids>=0)&(ids<d-40)),'address range')
        x = np.zeros((len(ids),1,32),dtype='<f4')
        x[:,:,4:8] = 1
        address = (math.sqrt(12*d)/8*dct_modes(d,40+ids)[:,None,:]).astype('<f4')
        if self.mode=='all':
            _,heads,_ = self.forward(x,address=address)
            observed = heads['MEM'][:,0]+.9*heads['LEARN'][:,0]
        else:
            z = normalize(self.affine(x,'input_projection')+address)
            y,_ = renewal(self.affine(z,'blocks.0.drive'),self.affine(z,'blocks.0.time'))
            rows = np.arange(d)
            probe = np.eye(4)[:,(rows//2)%4]*(1-2*(rows%2))*np.where(rows%16<8,.9,.1)
            readout = (probe/(2*CONTRAST*(d//16))).astype('<f4')
            observed = y[:,0]@readout.T
        require(np.isfinite(observed).all(),'invalid lexical response')
        codes = np.argmin(abs(observed[...,None]-levels()),axis=-1)
        return observed,VALUES[codes]

    def text(self,requests):
        require(self.mode!='base' and 1<=len(requests)<=64,'need 1..64 phrases with edits')
        index = {term:i for i,term in enumerate(self.vocab)}
        max_words = max(len(term.split()) for term in index)
        positions = []
        for s in requests:
            require(type(s) is str and len(s)<=4096,'invalid text or too long')
            words = re.findall('[a-z0-9]+',s.casefold())
            selected = set()
            for start in range(len(words)):
                for width in range(1,min(len(words)-start,max_words)+1):
                    key = ' '.join(words[start:start+width])
                    if key in index:
                        selected.add((index[key],3*start//len(words)))
            positions.append(sorted(selected))
        ids = sorted({j for selected in positions for j,_ in selected})
        learned = {}
        if ids:
            response,values = self.decode(ids)
            for i,j in enumerate(ids):
                learned[j] = dict(term=self.vocab[j],slot=j,response=response[i].tolist(),
                                  coefficients=values[i].tolist())
        raw = np.zeros((len(requests),4,4),dtype='<f4')
        for i,row in enumerate(positions):
            for j,b in row:
                raw[i,b] += learned[j]['coefficients']
        v = np.clip(raw,-1,1)
        x = encode(np.concatenate((v,v!=0,np.zeros_like(v),np.ones_like(v)),axis=-1))
        final,_,_ = self.forward(x)
        basis = dct_modes(self.width,range(32,40))
        weight = ((.36*basis[:4]+.64*basis[4:])*(8/math.sqrt(self.width))).astype('<f4')
        scores = final[:,-1]@weight.T
        results = []
        for i,s in enumerate(requests):
            best = np.sort(scores[i])
            active = best[-1]>=.143 and best[-1]-best[-2]>=.032
            tag = 1+int(scores[i].argmax()) if active and positions[i] else 0
            results.append(dict(text=s,proposal=tag,domain=DOMAINS[tag],
                                scores=scores[i].tolist(),
                                terms=[dict(**learned[j],time_bin=b) for j,b in positions[i]]))
        return dict(**self.receipt(),readout='four_step_domain',requests=results)

    def restore(self,path,stream):
        with np.load(path,allow_pickle=False) as saved:
            require(set(saved.files)=={'meta','state','check'},'state fields')
            meta = str(saved['meta'])
            previous = saved['state']
            info = json.loads(meta)
            check_f32(previous,(self.layers,2,1,self.width))
            require(state_check(meta,previous)==str(saved['check']),'state checksum')
            require(info['model']==self.identity and info['stream']==stream
                    and type(info['cursor']) is int and info['cursor']>0,'state identity')
            return previous,info['cursor']

    def events(self,rows,stream='demo',resume=None,save=None):
        require(type(stream) is str and 0<len(stream)<=200,'empty or oversized stream identifier')
        previous,cursor = self.restore(resume,stream) if resume else (None,0)
        x = event_features(rows)
        _,heads,state = self.forward(x,previous)
        choice = proposals(heads,x[...,12:16])[0]
        info = dict(model=self.identity,stream=stream,cursor=cursor+len(rows))
        meta = json.dumps(info,sort_keys=True,separators=(',',':'))
        identity = state_check(meta,state)
        if save:
            with Path(save).open('xb') as f:
                np.savez(f,meta=meta,state=state,check=identity)
        return dict(**self.receipt(),stream=stream,start=cursor,next=info['cursor'],
            terminal_shape=list(state.shape),state_checksum=identity,
            proposal=choice.tolist(),signals={k:heads[k][0].tolist() for k in HEADS})


def state_check(meta,previous):
    check = sha256(meta.encode('utf-8'))
    check.update(np.ascontiguousarray(previous))
    return check.hexdigest()


def check_package(model,bundle,edits):
    """Use already archived event inputs and independent saved outputs as controls."""
    src = Path(bundle)/'corrected'/model.size/'predictions.npz'
    with np.load(src,allow_pickle=False) as original:
        # One complete sequence, with both unavailable and eligible actions.
        x = original['x'][-1:]
    if model.mode=='base':
        ref = src
    else:
        name = 'local.npz' if model.mode=='first' else 'full.npz'
        ref = Path(edits)/'event_replay'/model.size/name
    _,actual,_ = model.forward(x)
    with np.load(ref,allow_pickle=False) as control:
        reference = {k:control[k][-1:] for k in HEADS}
        errors = {k:float(abs(actual[k]-reference[k]).max()) for k in HEADS}
        require(all(np.isfinite(v) and v<2.e-5 for v in errors.values()),'event head mismatch')
        before = proposals(reference,x[...,12:16])
        after = proposals(actual,x[...,12:16])
        require(np.array_equal(before,after),'event proposal mismatch')
        result = dict(**model.receipt(),events=x.shape[1],max_abs=errors,proposal_mismatches=0)
        if model.mode!='base':
            n = len(model.vocab)
            scores,decoded = model.decode(np.arange(n+32))
            require(np.array_equal(decoded,control['decoded']) and not np.any(decoded[n:])
                    and hash_array(decoded[:n])==model.lexicon_digest,'lexical decoding mismatch')
            peak = float(np.max(abs(scores-control['scores'])))
            require(peak<2.e-5,'lexical response mismatch')
            result.update(known=n,reserved=32,lexical_max_abs=peak,lexical_mismatches=0)
        return result


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('models',type=Path,help='parent directory produced by restore_weights.py')
    ap.add_argument('edits',type=Path,help='extracted internal edits package')
    ap.add_argument('size',choices=PINS)
    ap.add_argument('--mode',choices=MODES,default='first')
    src = ap.add_mutually_exclusive_group()
    src.add_argument('--events',type=Path,help='JSON array, defaults to the four-event example')
    src.add_argument('--text',action='append',help='domain probe in English, repeatable')
    src.add_argument('--check',type=Path,metavar='BUNDLE',help='verify against archived results')
    ap.add_argument('--stream',default='demo')
    ap.add_argument('--resume',type=Path)
    ap.add_argument('--save',type=Path)
    args = ap.parse_args()
    if (args.text or args.check) and (args.resume or args.save or args.stream!='demo'):
        ap.error('continuation state applies only to events')
    try:
        m = Model(args.models,args.edits,args.size,args.mode)
        if args.check:
            out = check_package(m,args.check,args.edits)
        elif args.text:
            out = m.text(args.text)
        else:
            data = DEMO if not args.events else json.loads(args.events.read_bytes())
            out = m.events(data,args.stream,args.resume,args.save)
        print(json.dumps(dict(research_only=True,executes_actions=False,**out),allow_nan=False))
    except (ValueError,ArithmeticError,OSError,KeyError,TypeError) as exc:
        print(f'Unable to evaluate: {exc}',file=sys.stderr)
        return 1
    return 0


if __name__=='__main__':
    sys.exit(main())
