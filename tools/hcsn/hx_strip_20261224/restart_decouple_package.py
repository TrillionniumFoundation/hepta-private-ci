"""Run all original context scores and reuse the same six models for the timing ablation."""

from pathlib import Path
import sys
from restart_context_package import build as base


def build():
    s = base()

    def insert(old, new):
        nonlocal s
        assert s.count(old) == 1
        s = s.replace(old, new)

    insert(
        "        fused = fn.scaled_dot_product_attention(self.rotate(q), self.rotate(k), v, is_causal=True)",
        """        if getattr(self, "local_mask", None) is None:
            fused = fn.scaled_dot_product_attention(self.rotate(q), self.rotate(k), v, is_causal=True)
        else:
            fused = fn.scaled_dot_product_attention(
                self.rotate(q), self.rotate(k), v, attn_mask=self.local_mask[:t, :t]
            )""",
    )
    insert(
        "def fit(data, engines, k, seed, smoke):",
        Path(__file__).with_name("restart_tempo.py").read_text()
        + "\n\ndef fit(data, engines, k, seed, smoke):",
    )
    insert(
        "        scores=scores,",
        "        scores=scores,\n        extra=decoupled(net, stream, sliced, scores),",
    )
    insert("context_device.json", "tempo_device.json")
    compile(s, "tempo_job.py", "exec")
    return s


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(build())
