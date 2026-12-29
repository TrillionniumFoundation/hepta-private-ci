"""Reserve 77 physical output pairs. The mutable address space may overlap input directions."""
from hashlib import sha256
import math
from pathlib import Path
import numpy as np
from ..retain_20261228.field import D,Q,Physical,Stem,require,hash_array
from ..standalone_20261228.hcsn import dct_modes,normalize,renewal,levels,VALUES,CONTRAST
from ..intent77_20261228.field import ROWS,PAIRS,WIDTH,FIRST,responses
from ..intent77_20261228.write import open_patch

NAMES = ("drive","time")
ALL = np.arange(D)
FREE = np.ones(D,dtype=bool)
FREE[ROWS] = False
LIVE = np.flatnonzero(FREE)
CHANNEL = (ALL//2)%4
SPEED = (ALL%16>=8).astype(int)
FINGERPRINTS = {"drive":"e5fef370b6e0351b1213a0a7972ef50c76d32664b7bcaf95b9f5d912ee1cc093",
                "time":"9598c7440458502eb82fd752ad17948e4cb7103338a6569a4610f40a2c0e643d"}
ARCHIVE = "e45d6be9876b548cd28b3be97cd523738831f1107b79f57760389ba4354c4bd8"


def sha(raw):
    return sha256(raw).hexdigest()


def archive_hashes(file):
    # These arrays are only hashed. No task examples, labels, decoded features or decisions.
    require(sha(file.read_bytes())==ARCHIVE,"wrong archive")
    with np.load(file,allow_pickle=False) as stored:
        require(set(stored.files)==set(NAMES),"unexpected archive keys")
        values = {k:hash_array(stored[k]) for k in NAMES}
    require(values==FINGERPRINTS,"runtime arrays changed")
    return values


def readout():
    require(len(np.unique(ROWS))==154 and len(LIVE)==870 and np.all(~FREE[PAIRS]) and
            (PAIRS[:,0]%2==0).all() and np.all(PAIRS[:,1]-PAIRS[:,0]==1),"partition")
    out = np.zeros((4,D),"<f4")
    counts = np.zeros((2,4),int)
    for lane in range(4):
        for j,mass in enumerate((.9,.1)):
            use = FREE&(CHANNEL==lane)&(SPEED==j)
            pairs = int((use&(ALL%2==0)).sum())
            require(2*pairs==int(use.sum()) and pairs>0,"orphan lane")
            counts[j,lane] = pairs
            out[lane,use] = (1-2*(ALL[use]%2))*mass/(2*CONTRAST*pairs)
    require(not out[:,ROWS].any() and np.count_nonzero(out)==870,"readout locations")
    return out,counts


def synthetic():
    # 75 independent probes and their negatives span the shared input modes.
    modes = dct_modes(D,np.arange(FIRST,FIRST+WIDTH))
    return np.ascontiguousarray(np.vstack([modes,-modes])*math.sqrt(D),dtype="<f4")


class Installed(Stem):
    def install(self,patch,manifest,folder):
        self.phrase = self.origin
        self.old_time = self.cached["blocks.0.time.weight"]
        self.manifest = manifest
        self.patch = open_patch(patch,"0.1B",manifest)
        self.time_path = folder/"active_time.f32"
        for name,w in zip(NAMES,(self.phrase,self.old_time),strict=True):
            require(hash_array(w)==manifest[name]["parent_tensor"] and
                    hash_array(w[ROWS])==manifest[name]["before"],"parent slice")
            full = w.copy()
            full[ROWS] = self.patch[name]
            require(hash_array(full)==manifest[name]["post_tensor"],"installed tensor")
            if name=="drive":
                self.origin = full
            else:
                with self.time_path.open("xb") as fp:
                    fp.write(full.tobytes())
                self.cached["blocks.0.time.weight"] = np.fromfile(self.time_path,"<f4").reshape(D,D)
        self.selected = self.origin
        self.mapping,self.counts = readout()
        self.probes = synthetic()
        self.anchor = self.probe()
        self.frozen = self.protected()
        self.parent = sha(b"ROWISO01"+self.origin.tobytes()+self.time.tobytes()+self.mapping.tobytes()+
                          b"".join(self.cached["blocks.0."+k+".bias"].tobytes() for k in NAMES))
        for x in (self.phrase,self.origin,self.old_time,self.time,self.mapping,self.probes,*self.patch.values()):
            x.setflags(write=False)

    @property
    def time(self):
        return self.cached["blocks.0.time.weight"]

    def protected(self):
        rows = [w[ROWS].tobytes() for w in (self.selected,self.time)]
        bias = [self.cached["blocks.0."+name+".bias"][ROWS].tobytes() for name in NAMES]
        return sha(ROWS.astype("<i8").tobytes()+b"".join(rows+bias))

    def probe(self):
        lookup = {k:(mat,self.cached["blocks.0."+k+".bias"])
                  for k,mat in zip(NAMES,(self.selected,self.time),strict=True)}
        return responses(self.probes,lookup)

    def decode(self,ids):
        if not hasattr(self,"mapping"):
            return super().decode(ids)
        idx = np.asarray(ids,dtype=int)
        require(idx.ndim==1 and len(idx)>0 and np.all((idx>=0)&(idx<D-40)),"address")
        x = np.zeros((len(idx),1,32),"<f4")
        x[:,:,4:8] = 1
        addr = (math.sqrt(12*D)/8*dct_modes(D,idx+40)[:,None,:]).astype("<f4")
        z = normalize(self.affine(x,"input_projection")+addr)
        states,_ = renewal(self.affine(z,"blocks.0.drive"),self.affine(z,"blocks.0.time"))
        scores = states[:,0]@self.mapping.T
        require(np.isfinite(scores).all(),"readout")
        return scores,VALUES[np.argmin(abs(scores[:,:,None]-levels()),axis=-1)]


class Partition(Physical):
    kind = b"ROWISO01"

    def materialize(self,field):
        revised = self.model.origin.copy()
        factors = (field.astype(float)/Q).astype("<f4")
        for lane in range(4):
            mask = FREE&(CHANNEL==lane)
            revised[mask&(ALL%2==0)] += factors[lane]
            revised[mask&(ALL%2==1)] -= factors[lane]
        return field.tobytes()+revised.tobytes()

    def select(self,body):
        super().select(body)
        require(self.model.protected()==self.model.frozen,"protected affine dependency changed")
