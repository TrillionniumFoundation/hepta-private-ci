"""Explicit scan execution variant; pinned source and identities stay intact."""
import torch
from tools.hcsn.direct_stem_20261227.upstream.model import (
    HCSNBlock, HCSNStem, affine_coefficients,
)
from .scan import renewal_scan


class LinearWorkBlock(HCSNBlock):
    def flow_from_preact(self, drive_pre, time_pre, initial_state=None,
                         scan_mode=None):
        if scan_mode in ("sequential", "parallel"):
            return super().flow_from_preact(drive_pre, time_pre, initial_state,
                                            scan_mode)
        q = affine_coefficients(drive_pre, time_pre, self.config.dt_min,
                                self.config.dt_max)
        if initial_state is None:
            b0 = torch.full_like(q["dt"][:, 0], self.config.initial_boundary)
            a0 = torch.full_like(b0, self.config.initial_ready)
        else:
            b0, a0 = (v.to(device=drive_pre.device, dtype=q["dt"].dtype)
                      for v in initial_state)
        b, ready = renewal_scan(q, (b0, a0), scan_mode or "manual")
        previous_b = torch.cat((b0[:, None], b[:, :-1]), dim=1)
        previous_ready = torch.cat((a0[:, None], ready[:, :-1]), dim=1)
        lam = .5 + q["hit"]
        events = q["hit"] * (q["equilibrium"] * q["dt"] -
                 (previous_ready - q["equilibrium"]) *
                 torch.expm1(-lam * q["dt"]) / lam)
        return dict(q, b=b, ready=ready, previous_b=previous_b,
                    previous_ready=previous_ready, boundary=6 * (b - .375),
                    events=events, final_state=(b[:, -1], ready[:, -1]))


class LinearWorkStem(HCSNStem):
    """Bind this class, scan mode, dtype and device as a distinct profile."""
    def _make_blocks(self, config, device, dtype):
        self.config = config
        self.blocks = torch.nn.ModuleList([
            LinearWorkBlock(config, device=device, dtype=dtype)
            for _ in range(config.layers)
        ])
