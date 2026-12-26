"""Read-only viewer. A restart gets a fresh approval and a trusted target epoch."""
import json
from pathlib import Path
import sys

from prefix import root
from stream_owner import require
from ..student_teacher_dynamic.worker import serve,predict,unpack
from . import codec


class Viewer:
    def __init__(self,path):
        self.path = path
        self.epoch = 0
        self.closed = False
        self.active = self.pending = self.base = self.episodes = None

    def handle(self,op,*args):
        require(not self.closed,"closed")
        if op=="approve":
            require(len(args)==1 and args[0] is True and self.episodes is None,"read-only approval")
            self.episodes = tuple(tuple(unpack(t)) for t in json.loads(self.path.read_bytes()))
            return ["approved"]
        require(self.episodes is not None,"read-only approval")
        if op=="revoke":
            self.active = self.pending = self.base = self.episodes = None
            self.closed = True
            return ["closed"]
        require(args and type(args[0]) is int and args[0]>0,"current revision")
        epoch = args[0]
        if op=="anchor":
            require(not self.epoch and len(args)==1,"fresh coordinator target")
            self.epoch = epoch
            return ["paused",epoch]
        if op=="pause":
            require(self.active is not None and epoch==self.epoch+1 and
                    len(args)==2 and args[1] in ("join","withdraw"),"version transition")
            self.base = self.active if args[1]=="join" else None
            self.active = self.pending = None
            self.epoch = epoch
            return ["paused",epoch]
        require(epoch==self.epoch,"unexpected revision")
        if op=="offer":
            require(len(args)==5 and self.active is None,"invalid phase")
            _,base,digest,kind,body = args
            if self.pending is None:
                value = codec.decode(epoch,base,digest,kind,body,self.base)
                self.pending = root(args),digest,value
                self.base = None
            else:
                require(root(args)==self.pending[0],"different candidate")
            return ["staged",epoch,digest]
        if op=="commit":
            require(self.pending is not None and len(args)==2 and self.pending[1]==args[1],"unconfirmed")
            self.active = self.pending[2]
            self.pending = None
            return ["active",epoch]
        require(op=="predict" and self.active is not None,"inactive model")
        model,fit = self.active
        return ["scored",epoch,predict(self.episodes,{int(k):v for k,v in model.items()},fit)]


if __name__=="__main__":
    serve(Viewer(Path(sys.argv[1])))
