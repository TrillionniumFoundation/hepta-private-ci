"""Local ports for a scoped coordination experiment. Never invoked at import."""
import os
from pathlib import Path
import sys
from types import SimpleNamespace

import numpy as np

from fashion import Engine, features, original
from live_roles import Roles
from writers import PRICE, ensure


def write(path,array):
    with path.open("xb") as f:
        f.write(np.asarray(array,dtype="<i8").tobytes())
        f.flush()
        os.fsync(f.fileno())


def table(path):
    values = np.fromfile(path,dtype="<i8").reshape(4,8,10)
    ensure(np.all(np.abs(values)<=1<<22),"table bounds")
    return values


def task(engine,policy,ids,views,root,stem):
    low = engine.read(engine.x[ids],views)
    top,labels = features(low)
    request = engine.gate(policy,views,top,labels)
    cursor = 0
    if stem=="next.bin":
        checkpoint = np.fromfile(root/"next.cursor",dtype="<i8")
        ensure(checkpoint.shape==(1,) and int(checkpoint[0])==0,"reset checkpoint")
        cursor = int(checkpoint[0])
        write(root/"cursor.readback",checkpoint)
    for index,gate in enumerate(request):
        cursor = engine.debit(cursor,index,gate,len(ids))
    bought = request>0
    ensure(cursor==len(ids)*8192+int(bought.sum()),"balance")
    output = low.copy()
    if bought.any():
        output[bought] = engine.read(engine.x[ids[bought]])
    truth = engine.y[ids]
    cost = engine.roles.score(output,truth)+PRICE*bought
    write(root/stem,np.column_stack([ids,views,low,request,output,truth,cost]))
    write(root/(stem+".readback"),policy)


def run(stage,g,data,libs,root):
    ensure(g in (1,2),"generation")
    start = (800,26848)[g-1]
    ids = np.arange(start,start+2048)
    if stage=="init":
        write(root/"init.bin",original())
        return
    if stage=="train":
        data_rows = np.fromfile(root/"dataset.bin",dtype="<i8").reshape(2048,5)
        ensure(np.array_equal(ids,data_rows[:,0]),"ordered A")
        # No image corpus is opened by this stage.
        roles = Roles(libs)
        fit,_ = Engine.fit_words(SimpleNamespace(roles=roles),*data_rows[:,1:].T,g)
        write(root/"candidate.bin",fit)
        return
    engine = Engine(data,libs)
    if stage=="source":
        task(engine,table(root/"parent.bin"),ids,engine.view[ids],root,"experience.bin")
    elif stage=="dataset":
        low = engine.read(engine.x[ids],engine.view[ids])
        high = engine.read(engine.x[ids])
        write(root/"dataset.bin",np.column_stack([ids,engine.view[ids],low,high,engine.y[ids]]))
    elif stage=="evaluate":
        sink = {}
        report = engine.duel(table(root/"parent.bin"),table(root/"candidate.bin"),
                             np.arange(start+2048,start+26048),sink)
        write(root/"cheap.bin",sink["cheap"])
        write(root/"purchases.bin",sink["observed"])
        write(root/"verdict.bin",[*report["wealth_q32"][0],*report["wealth_q32"][1],
              {"adopt":1,"reject":2,"hold":0}[report["outcome"]],report["full_reads"]])
    elif stage=="consume":
        start = 52896+3552*(g-1)
        ids = np.arange(start,start+3552)
        views = np.random.default_rng(932811).integers(4,size=7104)[ids-52896]
        task(engine,table(root/"selected.bin"),ids,views,root,"next.bin")
    else:
        raise ValueError("unknown stage")


if __name__=="__main__":
    run(sys.argv[1],int(sys.argv[2]),*map(Path,sys.argv[3:6]))
