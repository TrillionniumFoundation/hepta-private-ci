"""Two complete causal inputs per stage. Built with the price, trainer and controls in char_job."""

CHARMS = (
    "add_z",
    "add_zt",
    "add_point",
    "add_tanh",
    "add_lif",
    "mul_z",
    "mul_zt",
    "mul_point",
    "mul_tanh",
    "mul_gate",
    "plus_z",
    "plus_zt",
    "plus_point",
    "plus_tanh",
    "gru",
    "zshift",
    "attn",
)
OriginalLM = LM


class TimePair(nn.Module):
    def __init__(self, stage, kind, engines):
        super().__init__()
        self.combine, self.kind = kind.split("_")
        self.shift = 1 << stage
        self.norm = nn.LayerNorm(32)
        if self.combine == "add":
            width = 86
            self.both = nn.Linear(64, width)
        else:
            width = 85
            self.left = nn.Linear(32, width)
            self.right = nn.Linear(32, width)
        self.down = nn.Linear(width, 32)
        self.engine = engines[2 if self.kind == "lif" else 1 if self.kind == "zt" else 0]

    def price(self, d):
        if self.kind == "tanh":
            return d.tanh()
        if self.kind == "lif":
            return self.engine(d)
        if self.kind == "point":
            return physical(self.engine(d.reshape(-1, 1, d.size(-1))).view_as(d))
        assert self.kind in ("z", "zt")
        return physical(self.engine(d))

    def forward(self, x):
        h = self.norm(x)
        # Startup frames have zero history input and a trainable projection bias.
        past = fn.pad(h, (0, 0, self.shift, 0))[:, : x.shape[1]]
        if self.combine == "add":
            v = self.price(self.both(torch.cat((h, past), dim=-1)))
        else:
            a, b = self.left(h), self.right(past)
            if self.kind == "gate":
                v = a * b.sigmoid()
            else:
                now, delayed = self.price(torch.cat((a, b), dim=-1)).chunk(2, dim=-1)
                v = now * delayed
                if self.combine == "plus":
                    v = now + v
        return self.down(v)


class PairLM(nn.Module):
    def __init__(self, kind, engines):
        super().__init__()
        self.word = nn.Embedding(65, 32)
        self.position = nn.Parameter(torch.randn(1, 64, 32) * 0.02)
        self.output = nn.Sequential(nn.LayerNorm(32), nn.Linear(32, 65))
        self.blocks = nn.ModuleList([TimePair(j, kind, engines) for j in range(3)])

    def forward(self, idx):
        x = self.word(idx) + self.position[:, : idx.size(1)]
        for b in self.blocks:
            x = b(x)
        return self.output(x)


def LM(kind, engines):
    return PairLM(kind, engines) if "_" in kind else OriginalLM(kind, engines)
