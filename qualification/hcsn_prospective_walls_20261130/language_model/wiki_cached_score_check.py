"""Compare full score and all per-row aggregates before and after an interrupted evaluation."""
from pathlib import Path
import tempfile
from wiki_slots import lease
if __name__=="__main__":_slot=lease("supplement",1)
import torch
from torch import nn
from wiki_train import cached_score,score
from wiki_model import T


if __name__=="__main__":
    torch.set_num_threads(1)
    torch.manual_seed(11);model=nn.Sequential(nn.Embedding(256,8),nn.Linear(8,256))
    rows=torch.randint(0,256,(1200,T+1),dtype=torch.uint8)
    original=score(model,rows)
    with tempfile.TemporaryDirectory() as d:
        root=Path(d)
        first=cached_score(model,rows,root)
        (root/"0001.npz").unlink()
        resumed=cached_score(model,rows,root)
        class FailIfRun(nn.Module):
            def forward(self,x):raise AssertionError("Complete cached run performed another forward")
        reread=cached_score(FailIfRun(),rows,root)
        assert original==first==resumed==reread
    print("76,800 targets; all scalar and 1,200 per-window losses exactly identical after cold, partial and complete replay")
