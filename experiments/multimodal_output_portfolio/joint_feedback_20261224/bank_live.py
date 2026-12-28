"""One actual output and budget, plus zero, one or two causal shadow generators."""
import json
from pathlib import Path
import numpy as np
import torch

from av_data import CUTS, digest
from bank_data import NETS
from bank_policy import policies
from condition import tasks
from condition_eval import load
from dates_data import TIMES
from dates_live import signal
from dates_native import CHARGE
from debit import reserve, UNIT
from joint_dates import D
from joint_dates_data import normalized
from joint_dates_live import Stream
from novel_train import prefix
from resource_opt import require


class BankStream(Stream):
    def __init__(self, root, debit):
        super().__init__(root, debit)
        frozen = json.loads(Path("bank-freeze.json").read_bytes())
        checkpoints = json.loads(Path("condition-freeze.json").read_bytes())
        require(all(digest(k) == v for k, v in frozen["sources"].items()), "source")
        self.scale = np.asarray(self.meta["scale"])
        self.networks = {b: load(root, checkpoints, key, dict(tasks())[key], self.scale)
                         for b, key in zip(("L", "H"), NETS)}
        self.plans, self.threshold = {}, []
        meta = json.loads(Path("dates-data.json").read_bytes())
        for subset in ("ordinary", "script"):
            file = root/"dates"/(subset+".json")
            require(digest(file) == meta["sets"][subset]["rule"], "rule")
            self.threshold.append(json.loads(file.read_bytes())["cuts"]["dist"])
            for name, (mode, group, table) in policies(root, subset, frozen).items():
                item = self.plans.setdefault(name, (mode, group, []))
                require((mode, group) == item[:2], "same policy")
                item[2].append(np.floor(table*UNIT).astype(np.int64))
        for name, (mode, group, arms) in self.plans.items():
            self.plans[name] = mode, group, np.stack(arms)

    @torch.inference_mode()
    def run(self, key, receive, stop):
        mode, group, actions = self.plans[key]
        states, chunks, outputs, trace, cash_trace = {}, [], [], [], []
        begin, fee = 0, UNIT
        for t, end in enumerate(TIMES):
            fee -= CHARGE[t]
            require(fee >= 0, "reserve")
            chunk = np.array(receive(begin, end), dtype=np.float64, copy=True)
            require(chunk.ndim == 3 and chunk.shape[1:] == (end-begin, 111)
                    and len(chunk) > 0 and np.isfinite(chunk).all(), "input")
            if t == 0:
                n = len(chunk)
                routing = (~np.isin(prefix(chunk), self.support)).astype(int)
                flag = torch.tensor(routing[:, None], dtype=D)
                base = torch.tensor(self.base, dtype=D).expand(n, -1)
                current = base.numpy().copy()
                previous = current.copy()
                for b in group:
                    if b != "R":
                        states[b] = self.networks[b].initial(base)
                bins = np.zeros(n, int)
                cash, held = [15*UNIT]*n, [(0,)*4]*n
            require(len(chunk) == n, "ordered batch")
            chunks.append(chunk)
            proposal = self.expert[t](np.concatenate(chunks, 1))
            # The same ridge calculation is shared between the signal and all residual offers.
            options = {"R": proposal}
            if states:
                z = torch.tensor(normalized(chunk, self.stats), dtype=D)
                first = torch.tensor(proposal, dtype=D)
                for b, state in states.items():
                    states[b], _, v, _ = self.networks[b].update(state, z, base, first, flag, t)
                    options[b] = v.numpy()
            if mode == "single":
                node = t
            else:
                if t == 0 or mode == "feedback":
                    distance = signal(proposal, previous, self.scale)
                    threshold = np.array([a[t] for a in self.threshold])[routing, bins]
                    bins = 2*bins+(distance > threshold)
                node = bins+(2*t if mode == "preset" else 2**(t+1)-2)
            units = actions[routing, node]
            total = units.sum(2)
            require(units.min() >= 0 and total.max() <= UNIT, "shares")
            receipt = [reserve(self.debit, p, q, b) for p, q, b in
                       zip(held, total.tolist(), cash, strict=True)]
            require(None not in receipt, "debit")
            held, cash = zip(*receipt)
            for m, (l, r) in enumerate(zip(CUTS, CUTS[1:])):
                for j, b in enumerate(group):
                    current[:, l:r] += (units[:, m, j:j+1]/UNIT)*(options[b][:, l:r]-self.base[l:r])
            require(np.isfinite(current).all(), "numeric output")
            outputs.append(current.copy())
            cash_trace.append(np.asarray(cash)+fee)
            trace.append(units)
            previous, begin = proposal, end
            if stop(t):
                return np.stack(outputs, 1), np.stack(trace, 1), np.stack(cash_trace, 1)
        raise ValueError("delivery required")
