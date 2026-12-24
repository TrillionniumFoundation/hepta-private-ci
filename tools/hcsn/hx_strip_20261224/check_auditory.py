"""Check all matched clock interventions and sequential outputs without downloading audio."""

import json
from hashlib import sha256
from pathlib import Path
import numpy as np
import torch
from check_shd import review, evaluate
from auditory_clock import quantiles, clock_index
from shd_bins import bin_events
from progress_clock import fit_clock, convert, verify_prefix
from progress_stream import ProgressStream, SpikeClassifier
from hepta_flow import HeptaContinuousSpiking

SOURCES = {
    "auditory_bench.py": "e9448829f1965a58ffc8962c3f6f80bce13352f79e96e695e0f0550c337a7a93",
    "auditory_clock.py": "9bdfd0dbe6c9ef5030e70487fc6d0b1e1aa7cf2fc598258ef26b05559df67f9f",
    "auditory_clock.json": "3151f92b3c6f03932c15476cbd5639a21dd92ab7b66e3edea22738a4598b816f",
    "progress_clock.py": "2958315fe418782b88b9fa5ae2f4e7e15cf5cf99e0fcce5d8412406464153b0e",
    "progress_clock.json": "62fd779d5b5a365e858db29155c2c21d84bdc6ebc6bf40fed09a67e04cdd405c",
    "progress_bench.py": "07691b37457cd27b299f57b545ba859eaa60ae2c2a56bbc397ab21148791a741",
    "progress_stream.py": "e5c71f856db090762c5ef2ae69d5ce06f49a0185b7e66648b4ab33a6ae4b44a2",
    "progress_replay.py": "04861e53e6d38486c0c29c6b9c253df82cca802b5f42b99fe9aec016c037c6de",
    "progress_replay.json": "f957fa0a9f240d91197294bf6fe48f802571b683afaa50b7d693a3425cda16a0",
    "stream.json": "ac602c7557110d9e95fba122c95a35054eea89205579287d79932d8f427b9937",
    "ears_u.json": "24988393b8aff436d2207df5efa384227e9c940275d1ad75115d8f4e5a02f5d6",
    "ears_q.json": "62197101e80fbe9152a9c52e9806a3c89026adace4bf1a3c34edfbc1294b6bdd",
    "ears_r.json": "59af8446d5c5695171d93c5c82a7f945cbd96147e5efde5eef814e215142eafd",
    "speech_bands.json": "5a4007241c9ee6f1e4109dcdf359ad7407dff4bcfc75e45f81477b3f0de92899",
    "speech_end.json": "55bfdb8b24ce9f3abb7406745cbaacd04edc47e79ccc32010a8bb198d6e63959",
    "speech_total.json": "3bb042d1379ffd68b6e39fc72e143757b32c7bc37c1fbb6360602009bc155039",
}


def synthetic():
    torch.set_num_threads(1)
    torch.manual_seed(104)
    t = np.array(
        [0, 0, 0.01, 0.07, 0.1, 0.15, 0.2, 0.3, 0.3, 0.3, 0.5, 0.7, 1.1, 1.1, 1.12, 1.13],
        dtype=np.float16,
    )
    u = np.arange(len(t), dtype=np.uint16) * 10
    assert bin_events(t, u).sum() == len(t)
    edges = quantiles([(t, u)])
    assert np.array_equal(edges, t[1:-1:2])
    a, b = clock_index(t, edges)
    assert len(set(b[7:10])) == 1 and np.all(np.diff(a) >= 0)
    g = np.random.default_rng(56)
    X = g.poisson(0.35, (43, 140, 70)).astype("u2")
    for flag in (False, True):
        w = fit_clock(X[:-4], flag)
        sample = X[-4:]
        verify_prefix(sample, w)
        blocks, _ = convert(sample, w)
        for i, row in enumerate(sample):
            state = ProgressStream(w)
            buf = [item for a in row for item in state.push(a)]
            assert np.array_equal(np.stack(buf), blocks[i])
            try:
                state.push(row[0])
            except ValueError:
                pass
            else:
                raise AssertionError("accepted event past end")
    model = HeptaContinuousSpiking(70, 20, width=5, dtype=torch.double)
    c = torch.ones(70, dtype=torch.double)
    streaming = SpikeClassifier(w, model, c, c)
    with torch.no_grad():
        calls = [streaming.push(a) for a in sample[0]]
        assert all(x is None for x in calls[:-1])
        expected = model(torch.tensor(blocks[0:1], dtype=torch.double).log1p() - 1)
        torch.testing.assert_close(calls[-1], expected, rtol=1e-9, atol=1e-9)


def data(p):
    return json.loads(Path(p + ".json").read_bytes())


def main():
    for p, h in SOURCES.items():
        assert sha256(Path(p).read_bytes()).hexdigest() == h, p
    synthetic()
    initial = review()
    n = data("shd_counts")["test"]["speakers"]
    channels = ["dual", "call", "put", "fresh", "point"]
    matched = ["hcsn", "lif", "tanh", "attention", "write", "linear"]
    clock = data("auditory_clock")
    assert len(set(clock["edges"])) == 7 and sorted(clock["edges"]) == clock["edges"]
    for suffix, name in zip("uqr", ("uniform", "quantiles", "relative"), strict=True):
        d = data("ears_" + suffix)
        print(name)
        assert not d["smoke"] and d["clock"] == name and d["threads"] == 1
        assert max(max(d["verify"][q]) for q in channels[:-1]) < 1e-10
        if suffix == "u":
            old = [r for r in initial if r["method"] == "fixed"]
            now = [r for r in d["results"] if r["method"] == "dual"]
            for x, y in zip(old, now, strict=True):
                for key in ["seed", "losses", "pred", "speakers"]:
                    assert x[key] == y[key]
        else:
            assert list(map(sum, clock[name]["counts"])) == [63993588, 18631462]
        evaluate(d["results"], n, channels + ([] if suffix == "u" else matched), 19)
    info = data("progress_clock")
    replay = data("progress_replay")
    for mode, p in [("total", 560), ("bands", 3500), ("end", 0)]:
        d = data("speech_" + mode)
        assert d["clock"] == mode and d["threads"] == 1 and info[mode]["parameters"] == p
        for key, events in [("train", 63993588), ("test", 18631462)]:
            v = info[mode][key]
            assert 0 <= v["agree"] <= v["events"] == events and 0 <= v["mae"] <= 1
            if mode == "end":
                assert v["agree"] == events and v["mae"] == 0
        if mode != "end":
            assert info[mode]["test"]["digest"] == replay[mode]["hash"]
            assert replay[mode]["examples"] == 2264
        print(mode)
        evaluate(d["results"], n, matched, 57)
    ref = next(
        q for q in data("speech_bands")["results"] if q["method"] == "hcsn" and q["seed"] == 11
    )
    rows = replay["scores"]
    assert rows["pred"] == rows["reference"] == ref["pred"] and rows["correct"] == ref["correct"]
    assert rows["examples"] == 2264 and rows["changed"] == rows["batch_changed"] == 0
    assert max(rows["max_delta"], rows["batch_delta"]) < 0.002


if __name__ == "__main__":
    main()
