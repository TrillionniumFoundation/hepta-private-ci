"""Read original and clean-run P01 in parallel and check rejection of broken evidence."""
import copy
import json
from pathlib import Path
import sys
from circuit_archive import emit, inventory, need, parse
from circuit_math import chronology,run


def must_refuse(f,*args):
    try:
        f(*args)
    except ValueError:
        return
    raise ValueError('mutation accepted')


def check(repo,folder):
    trace=run(repo)
    root=Path(folder)
    files={'P01/'+p.name:p.read_bytes() for p in root.iterdir() if p.is_file()}
    name='P01/ORIGINAL.jsonl'
    need(len(files)==17,'journal and sixteen payloads')
    rerun=chronology(files,name)
    need(rerun==trace['prequential'],'P01 rerun totals')
    rejected=0
    for key,data in files.items():
        if key!=name:
            must_refuse(chronology,{**files,key:data[:-1]+bytes([data[-1]^1])},name)
            rejected+=1
    raw=[parse(line) for line in files[name].splitlines()]
    def reject(data):
        mutated=b''.join(json.dumps(row).encode()+b'\n' for row in data)
        must_refuse(chronology,{**files,name:mutated},name)
    for i in range(8):
        j=11*i+1
        changes=((2,'actual','Ok(MemoryCellReadoutV1 { value: 1, logits_q24: [999] })'),
                 (3,'synthetic',False),(9,'production_owner_adoption',True),
                 (10,'integer_objective_improvement','1'),(10,'deployed_loss_so_far','0'))
        for n,field,value in changes:
            x=copy.deepcopy(raw)
            x[j+n]['actual'][field]=value
            reject(x)
            rejected+=1
        x=copy.deepcopy(raw)
        x[j+2],x[j+3]=x[j+3],x[j+2]
        x[j+2]['sequence'],x[j+3]['sequence']=j+2,j+3
        reject(x)
        rejected+=1
    reject(raw[:-1])
    must_refuse(parse,b'{"a":1,"a":1}')
    must_refuse(inventory,{'a':b''},[],'name',[])
    return dict(matched=rerun,rejected=rejected+3)


if __name__=='__main__':
    emit(check(sys.argv[1],sys.argv[2]))
