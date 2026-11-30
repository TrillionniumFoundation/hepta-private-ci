"""Check immediate boundary hits, zero-length windows and invalid physical inputs."""
import json
from pathlib import Path
import sys
import torch

root=Path(__file__).resolve().parent
sys.path.insert(0,str(root))
sys.path.insert(0,str(root.parent/'doob'))
from torch_rollover import RolloverCountCell
from torch_cell import count_tail


def main(table):
    cpu=lambda x:torch.tensor(x,dtype=torch.float64)
    module=RolloverCountCell(table)
    zero,negative,reset,noise,dead,one=map(cpu,[0,-.01,.24,.45,.08,1.])
    def hx(margin,time,n):
        return module(margin,reset,dead,time,noise,cpu(.025),cpu(.018),cpu(-.25),n)
    def h(margin,time,n):
        return count_tail(margin,cpu(3.),noise,time,reset,dead,n)
    output={}
    for name,cell in [('full_rollover',hx),('perpetual_dual',h)]:
        assert abs(cell(negative,one,1).item()-1)<1.e-12
        assert cell(negative,zero,1).item()==1
        assert cell(negative,zero,2).item()==0
        assert cell(reset,zero,1).item()==0
        assert cell(zero,dead,2).item()==0
        tail=cell(negative,one,2)
        control=cell(reset,one-dead,1)
        assert abs((tail-control).item())<1.e-13
        try:cell(reset,-one,1)
        except ValueError:pass
        else:raise AssertionError('negative observation time accepted')
        output[name]={'fresh_pre_crossed_first':cell(negative,zero,1).item(),
                      'second_equals_future_restart_difference':(tail-control).item()}
    return output


if __name__=='__main__':
    table=json.loads((root/'price_table.json').read_text())
    print(json.dumps(main(table)),flush=True)
