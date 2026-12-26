"""Streaming inference with Q24 carry and real HIA debits. No targets in the call interface."""
import json
from pathlib import Path
import numpy as np
import torch
from av_data import digest, load, weights
from av_stage import check
from dates_data import TIMES
from dates_live import Content, output
from dates_native import CHARGE
from debit import reserve, UNIT
from joint_dates import D, Generator, State, tasks
from joint_dates_data import normalized
from novel_train import prefix
from resource_opt import require


class Stream:
    def __init__(self, root, debit):
        torch.set_num_threads(1)
        self.seal = json.loads(Path("joint-dates-freeze.json").read_bytes())
        self.meta = json.loads(Path("joint-dates-data.json").read_bytes())
        self.folder = root/"joint-dates"
        require(all(digest(k) == v for k, v in self.seal["sources"].items())
                and check(root/"hx") == self.seal["hx"]
                and digest(self.folder/"stats.npy") == self.meta["stats"], "training files")
        self.stats = np.load(self.folder/"stats.npy", allow_pickle=False)
        ids, train, targets = load(root, 0)
        w = weights(ids)
        self.base = w @ targets
        self.support = np.unique(prefix(train))
        self.expert = [Content(train[:, :k].reshape(len(train), -1), w, targets) for k in TIMES]
        self.debit = debit

    def load(self, key):
        file = self.folder/(key+".pt")
        require(digest(file) == self.seal["models"][key]["history"]["16"]["table"], "parameters")
        net = Generator(dict(tasks())[key], self.meta["scale"])
        net.load_state_dict(torch.load(file, map_location="cpu", weights_only=True), strict=True)
        return net.eval()

    @torch.inference_mode()
    def run(self, net, receive, stop):
        sent, chunks, receipts = [], [], []
        remaining, start = UNIT, 0
        for t, end in enumerate(TIMES):
            remaining -= CHARGE[t]
            require(remaining >= 0, "observation")
            chunk = np.array(receive(start, end), dtype=np.float64, copy=True)
            require(chunk.ndim == 3 and chunk.shape[1:] == (end-start, 111)
                    and len(chunk) > 0 and np.isfinite(chunk).all(), "input")
            if not t:
                n = len(chunk)
                flag = torch.tensor(~np.isin(prefix(chunk), self.support), dtype=D).reshape(n, 1)
                prior = torch.tensor(self.base).expand(n, -1)
                state = net.initial(prior)
                cash = [15*UNIT]*n
                held = [(0,)*4]*n
            require(n == len(chunk), "batch size")
            chunks.append(chunk)
            expert = None
            if net.content == "ridge":
                expert = torch.tensor(self.expert[t](np.concatenate(chunks, 1)), dtype=D)
            obs = torch.tensor(normalized(chunk, self.stats), dtype=D)
            new, plan, offer, _ = net.update(state, obs, prior, expert, flag, t)
            require(torch.isfinite(offer).all() and torch.isfinite(plan).all() and
                    plan.min() >= 0. and plan.max() <= 1., "proposal")
            a = np.floor(UNIT*plan.numpy()).astype(np.int64)
            booked = [reserve(self.debit, p, q, b) for p, q, b in zip(held, a.tolist(), cash, strict=True)]
            require(None not in booked, "reservation")
            held, cash = zip(*booked)
            amounts = torch.tensor(held, dtype=D)/UNIT
            balances = torch.tensor(cash, dtype=D)[:, None]/UNIT
            draft = state.current.numpy().copy()
            output(draft, offer.numpy()-self.base, a/UNIT)
            state = State(new.carry, amounts, balances, torch.from_numpy(draft))
            receipts.append(np.column_stack((a, np.array(cash)+remaining)))
            sent.append(draft)
            start = end
            if stop(t):
                return np.stack(sent, 1), np.stack(receipts, 1).astype("<u4")
        raise ValueError("delivery required")
