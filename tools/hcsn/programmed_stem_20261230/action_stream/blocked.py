"""Alternative input granularity for the same hypothesis bank. No additional lexical lookahead."""
from pathlib import Path
import sys
import copy
from itertools import islice
import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from action_stream.stream import Stream,projected,COLUMNS,CANDIDATES,token_source


class BlockStream(Stream):
    __slots__=()

    def feed(self,items):
        """Commit at most 16 tokens per block. A single push still exposes every prefix."""
        it=iter(items)
        keys=np.empty((len(COLUMNS),17),np.uint8)
        if len(COLUMNS)>255:
            raise ValueError("lane addresses no longer fit")
        while True:
            pending=copy.copy(self.lex)
            pending.seen=set(self.lex.seen)
            keys[:,0]=self.ids
            n=0
            for token in islice(it,16):
                row,local=pending.push(token)
                n+=1
                keys[:,n]=projected(CANDIDATES,row[COLUMNS],local)
            if not n:
                return self
            # Most significant byte is parent id. Remaining bytes are chronological
            # stimuli. Their lexicographic order is the same as n one-token splits.
            packed=np.ascontiguousarray(keys[:,:n+1]).view(np.dtype("V"+str(n+1))).ravel()
            _,first,inv=np.unique(packed,return_index=True,return_inverse=True)
            proposals=keys[first,:n+1]
            lanes=[]
            prev=-1
            for prior in proposals[:,0]:
                index=int(prior)
                parent=self.lanes[index]
                lanes.append(parent.fork() if index==prev else parent)
                prev=index
            buffer=np.empty((n,7),np.float64)
            for lane,values in zip(lanes,proposals[:,1:],strict=True):
                buffer[:]=values[:,None]
                lane.core.feed_scores(buffer)
                lane.peak=max(lane.peak,int(values.max()))
            self.lex=pending
            self.lanes=lanes
            self.work+=n*len(lanes)
            self.max_lanes=max(self.max_lanes,len(lanes))
            self.ids=inv.reshape(-1).astype(np.uint16)


def predict_blocked(text):
    return BlockStream().feed(token_source(text)).decision()
