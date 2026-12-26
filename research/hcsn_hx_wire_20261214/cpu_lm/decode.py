"""Follow-up to the main BP run. Decode tanh drive solely from the wire."""
import argparse
import ctypes as ct
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import train as base
from train import np, D, T, B, HERE, FLAGS


class Decoder(base.Kernel):
    def __init__(self, channels=None):
        super().__init__(channels)
        with TemporaryDirectory(dir=HERE) as tmp:
            so = Path(tmp)/"decoder.so"
            subprocess.run(["c++",*FLAGS,str(HERE/"decoder.cpp"),"-o",str(so)],check=True)
            self.receiver = ct.CDLL(str(so))
        f = np.ctypeslib.ndpointer(np.float64,flags=("C_CONTIGUOUS","ALIGNED"))
        self.receiver.decode.argtypes=[ct.c_int,f,f,ct.c_double,ct.c_double,f,f]
        self.receiver.decode.restype=ct.c_int
        self.receiver.pullback.argtypes=[ct.c_int,f,f,f]
        self.receiver.pullback.restype=None

    def receive(self, wire):
        if wire.shape!=(len(wire),T,D) or not 1<=len(wire)<=B:
            raise ValueError("wire shape")
        value, slopes = np.empty_like(wire), np.empty((*wire.shape,2))
        if self.receiver.decode(len(wire),wire,self.table,self.c0,self.p0,value,slopes):
            raise FloatingPointError("outside decoder table")
        return value, slopes

    def reverse(self,grad,slopes):
        if (grad.shape!=(len(grad),T,D) or not 1<=len(grad)<=B
                or slopes.shape!=(*grad.shape,2)):
            raise ValueError("decoder reverse shape")
        dm = np.empty_like(grad)
        self.receiver.pullback(len(grad),grad,slopes,dm)
        return dm

    def move(self,name,x,w,dy=None,tape=None):
        if name!="decode":
            raise ValueError(name)
        if dy is None:
            wire, sender, count = super().move("hx",x,w)
            result, slopes = self.receive(wire)
            return result,(sender,slopes),count
        sender, slopes = tape
        return super().move("hx",x,w,self.reverse(dy,slopes),sender)


def check(op,train):
    p=base.init(71)
    rows=train[np.array([111,1444])[:,None]+np.arange(T+1)]
    x=p["e"][rows[:,:T]]
    wire, tape, _ = base.Kernel.move(op,"hx",x,p["w"])
    v, slopes = op.receive(wire)
    error=dict(recovery=float(np.max(np.abs(v-tape[:,:,1]))))
    rng=np.random.default_rng(70)
    direction=rng.normal(size=wire.shape)
    direction/=np.linalg.norm(direction)
    probe=rng.normal(size=wire.shape)
    h=2e-5
    derivative=(op.receive(wire+h*direction)[0]-op.receive(wire-h*direction)[0])/(2*h)
    error["wire_vjp"]=float(abs(np.sum(probe*derivative)-np.sum(op.reverse(probe,slopes)*direction)))
    _, _, grads=base.loss(op,"decode",p,rows,True)
    for k in p:
        d=rng.normal(size=p[k].shape)
        d/=np.linalg.norm(d)
        def value(delta):
            return base.loss(op,"decode",{**p,k:p[k]+delta*d},rows)[0].mean()
        error[k]=float(abs((value(h)-value(-h))/(2*h)-np.sum(d*grads[k])))
    if error["recovery"]>1e-11 or max(error.values())>2e-8:
        raise ValueError(error)
    return error


def main(args):
    train, valid, test, sizes = base.read(args.corpus)
    op=Decoder()
    errors=check(op,train)
    print(errors,flush=True)
    payload=dict(hash=base.data.HASH,parts=sizes,check=errors,
                 train_tokens=base.EPOCHS*((len(train)-1)//(T*B))*T*B,
                 test_tokens=len(test)*T,rows=[])
    if args.output:
        base.train(op,"decode",3,train,valid,test,warm=True)
        for seed in base.SEEDS:
            row=base.train(op,"decode",seed,train,valid,test)
            payload["rows"].append(row)
            print(seed,row["cpu_s"],row["bpc"],flush=True)
            tmp=args.output.with_suffix(".partial")
            tmp.write_text(json.dumps(payload,allow_nan=False,indent=2)+"\n")
            tmp.replace(args.output)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("corpus",type=Path)
    parser.add_argument("--output",type=Path)
    main(parser.parse_args())
