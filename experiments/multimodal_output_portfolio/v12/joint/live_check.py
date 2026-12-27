"""Compare causal reads and emitted media with vectorized replay for all masks."""
import itertools
import sys

import torch

from serve import Portfolio, train, stopping


def verify(checkpoint):
    torch.set_num_threads(1)
    player = Portfolio(checkpoint)
    xs, _, _ = stopping.make("confirm")
    pattern = torch.tensor(list(itertools.product([False, True], repeat=4))).repeat(20,1)
    n = len(pattern)
    x = [v[:n] * pattern[:,m,None] for m,v in enumerate(xs)]
    codes, paid, calls = stopping.simulate(player.net, x, player.order, player.level, False)
    _, truth, _ = train.dictionary("cpu")
    total = 0
    for i in range(n):
        seen = []
        def get(m):
            if m in seen:
                raise AssertionError("duplicate read")
            seen.append(m)
            return x[m][i]
        readers = [(lambda m=m:get(m)) if x[m][i].any() else None for m in range(4)]
        result = player.predict(readers)
        assert seen == result["actions"]
        assert result["code"] == codes[i].item()
        assert result["dense_mac"] == (paid[i]+stopping.DENSE*calls[i]).item()
        pred = [torch.tensor(result[name]).reshape(1, -1) for name in ("text", "audio", "image", "video")]
        pred[0] = pred[0].log()
        token = truth[0].reshape(-1, 4, 8).argmax(-1)
        ids = train.semantic_scores(pred, token, truth).argmin(-1)
        total += int((ids == codes[i]).all())
    return dict(causal_replays=n, all_heads_decode_selected=total)


if __name__ == "__main__":
    print(verify(sys.argv[1]))
