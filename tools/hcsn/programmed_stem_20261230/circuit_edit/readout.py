"""Frozen inference using the compiled role weights and no source utterances."""
from edit import HERE,sensor,norm,decode,json,sha
class Readout:
    def __init__(self,mode='full'):
        self.mode=mode
        store=json.loads((HERE/'EXTEND_TRAIN.json').read_bytes())
        self.rows=store['rows'][mode]
    def predict(self,words):
        f=sensor(norm(words))
        if f is None:return None
        w={(role,p):self.rows.get(sha(p.encode()),(0,0))[role]
              for role in [0,1] for p in f[role+2]}
        return decode(f,w)
