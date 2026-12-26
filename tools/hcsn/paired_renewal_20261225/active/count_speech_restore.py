"""Restore the selected cold fits and cache their official test velocities for native replay."""

from pathlib import Path
import sys
import torch
from torch.nn import functional as F
from contact_speech import Speech, net
from cold_contact import onset
from shd_reversible import inputs, test, STEPS
from soft_record import decode
from vocab_model import digest
from relation_results import check, read


def restore(path, folder, seed):
    torch.set_num_threads(1)
    torch.set_default_dtype(torch.float64)
    src = read(f"crossing_{seed}_cold.json")
    check(src["fixed"]["sources"])
    old = src["row"]
    (x, y), _, (u, v, s) = inputs(path)
    torch.manual_seed(seed)
    model = Speech("cold")
    idx = torch.randint(
        len(y), (STEPS, 128), generator=torch.Generator().manual_seed(seed + 8511)
    )
    assert digest(idx) == old["order"]
    opt = torch.optim.AdamW(model.parameters(), lr=0.01, weight_decay=0.01)
    for i in idx[: old["selected"]]:
        opt.zero_grad(set_to_none=True)
        loss = F.cross_entropy(model(x[i]), y[i])
        loss.backward()
        opt.step()
    assert {k: digest(v) for k, v in model.state_dict().items()} == old["weights"]
    ev, pred = test(model, u, v)
    assert (pred.numpy() == decode(old["test"]["prediction"])).all()
    with torch.no_grad():
        h = torch.cat(
            [onset(net(model.enc(block).transpose(1, 2))) for block in u.split(128)]
        ).contiguous()
    folder.mkdir(exist_ok=True)
    torch.save(
        dict(h=h, y=v, speaker=s, weights=model.state_dict(), pred=pred),
        folder / f"grid_{seed}.pt",
    )
    print(seed, ev["hits"], int((h == 0).sum()), digest(h))


if __name__ == "__main__":
    restore(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
