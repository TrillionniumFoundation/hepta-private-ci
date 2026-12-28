"""Optional local deployment of the fixed seed with one callback per channel."""
import base64
import io
import json
from pathlib import Path

import numpy as np
import torch

import positive_arm as train
import positive_policy as stopping


class Portfolio:
    def __init__(self, path):
        cfg = json.loads(Path(path).read_text())
        self.net = train.Joint(cfg["mode"])
        with np.load(io.BytesIO(base64.b64decode(cfg["weights_npz"], validate=True)),
                     allow_pickle=False) as raw:
            self.net.load_state_dict({k: torch.from_numpy(raw[k]) for k in raw})
        if train.checksum(self.net.state_dict().values()) != cfg["sha256"]:
            raise ValueError("weight digest mismatch")
        _, self.order, self.level = cfg["policy"]
        if sorted(self.order) != [0, 1, 2, 3] or not 0 < self.level < 1:
            raise ValueError("invalid acquisition policy")
        self.net.eval()
        with torch.no_grad():
            self.tables = self.net.heads()
            self.defaults = stopping.default_cache(self.tables, 1)

    @torch.no_grad()
    def predict(self, readers):
        """None means unavailable. Each callback returns a flat vector of one modality."""
        if len(readers) != 4:
            raise ValueError("expected four callbacks or None")
        cache = self.defaults.clone()
        actions = []
        macs = 0
        for i, m in enumerate(self.order):
            observe = readers[m]
            if observe is not None:
                x = torch.as_tensor(observe(), dtype=torch.float32)
                if x.shape != (stopping.SIZES[m],) or not x.isfinite().all() or not x.any():
                    raise ValueError("invalid or empty observation")
                cache[0, m] = stopping.score_columns(x[None], self.tables[m])[0]
                macs += 64*stopping.SIZES[m]
                actions.append(m)
            elif i < 3:
                continue
            logits = stopping.decide(self.net, cache, False)
            confidence, key = logits.softmax(-1).max(1)
            macs += stopping.DENSE
            if confidence.item() >= self.level:
                break
        code = key.item()
        text = self.tables[0][code].reshape(4, 8).clamp_min(0)+1e-6
        return dict(actions=actions, code=code, confidence=confidence.item(), dense_mac=macs,
                    text=(text/text.sum(-1, keepdim=True)).tolist(),
                    audio=self.tables[1][code].clamp(-1, 1).tolist(),
                    image=self.tables[2][code].clamp(0, 1).reshape(6, 6).tolist(),
                    video=self.tables[3][code].clamp(0, 1).reshape(3, 6, 6).tolist())
