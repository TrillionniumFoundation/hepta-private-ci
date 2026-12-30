"""Compare all validation prefixes, restart boundaries and synthetic long streams."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
import numpy as np

from online import (ROOT, N, MODEL, HEADER, WORD_IDS, TASKS, IntentStream,
                    FlatStream, PINS, _identity)
from intent.route import route, state_scores, select
from intent.weights import drive, tokenize
from stem import recurrent

HERE = Path(__file__).resolve().parent
INPUT_PINS = {
    "intent/SOURCES.json": "54928372332b9bb26b20a814cca1b3ace1677a44133f529a7f491270fab393ff",
    "intent/RESULTS.json": "43b95a64dc88541a15b08455fc545a9dd91191dfc59f1f1d41dbeec72c649ecd",
    "intent/evaluate.py": "54d352fca315fa66eee260f54d7524f124ae9ef0181a487c8fee1b5dce2dcd1e",
    "intent_control/transformer.py": "517977736fc17a999d437a7dfe6301178b155af8c291c67e5e84657b2311c99f",
    "intent_control/WEIGHTS.json": "32f7f149a847a3db992c4aa422d3c9de47562d006bb752fd700041aad1175bda",
}


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(data):
    return sha256(data).hexdigest()


def read_validation(root):
    for name, expected in INPUT_PINS.items():
        check(digest((ROOT/name).read_bytes()) == expected, "frozen source "+name)
    files = json.loads((ROOT/"intent/SOURCES.json").read_text())["files"]
    allowed = {"validate_"+t+".json" for t in TASKS}
    check({Path(x["path"]).name for x in files} == allowed and len(files) == 7, "validation list")
    for basename in allowed:
        check(not (root/basename).is_symlink(), "unexpected validation link")
    # The pinned reader checks the byte count and Git blob of each listed file.
    from intent.evaluate import read
    rows, _ = read(root)
    check(len(rows) == 700, "validation count")
    return rows


def oracle(x):
    """Independent materialized prefix calculation with the frozen event and HIA code."""
    both = np.stack([x, -x])*MODEL["scale"]
    seq, calls = recurrent(both, "hia48", dt=MODEL["dt"])
    yes, no = seq.reshape(2, len(x), -1, N)
    w = np.asarray(MODEL["readout"])
    signal = ((w/w.sum())[None, :, None]*(yes-no)).sum(1)
    m = 1+MODEL["early"]*np.exp(-np.arange(len(x))/4.)
    f = signal*m[:, None]
    return (MODEL["peak"]*np.maximum.accumulate(f, axis=0)
            + MODEL["total"]*np.cumsum(f, axis=0)), calls


def same(a, b, reason):
    aa = np.asarray(a, dtype="<f8")
    bb = np.asarray(b, dtype="<f8")
    check(aa.shape == bb.shape and aa.tobytes() == bb.tobytes(), reason)


def clone(obj):
    data = obj.snapshot()
    twin = IntentStream.restore(data)
    check(twin.snapshot() == data, "checkpoint roundtrip")
    return twin


def validation(data):
    expected = json.loads((ROOT/"intent/RESULTS.json").read_text())
    rows = read_validation(data)
    calls = count = maxlen = 0
    correct = rejected = 0
    pred, compact = [], []
    prefixes, finals = sha256(), sha256()
    continuation_checks = 0
    for i, (text, label) in enumerate(rows):
        x = drive(text, MODEL)
        n = len(x)
        words = tokenize(text)
        batch = route(text)
        history, hits = oracle(x)
        same(history[-1], batch["scores"], "prefix oracle vs frozen route")
        full = IntentStream()
        for j, word in enumerate(words):
            same(full.feed_word(word), x[j], "word address")
            same(full.scores(), history[j], "word prefix")
            prefixes.update(full.scores().astype("<f8").tobytes())
        check(full.result() == batch, "frozen route dictionary")
        # Resume at a word boundary. Test the continuation against the exact state bytes.
        split = i % (n+1)
        left = IntentStream().feed_words(words[:split])
        resumed = clone(left)
        resumed.feed_words(words[split:])
        check(full.snapshot() == resumed.snapshot(), "resumed word block")
        # Resume inside a raw string chunk, including partial words and unknown tokens.
        k = (19*i+1) % (len(text)+1)
        raw = clone(IntentStream().feed_text(text[:k]))
        for j in range(k, len(text), 3):
            raw.feed_text(text[j:j+3])
        raw.finish()
        check(raw.result() == batch and clone(raw).result() == batch, "raw chunk")
        # A numeric stream receives no dictionary history.
        numeric = clone(IntentStream().feed_scores(x[:split]))
        numeric.feed_scores(x[split:])
        check(numeric.result() == batch, "numeric chunk")
        for obj in (raw, numeric):
            for a, b in zip(obj._arrays(), full._arrays()):
                check(a.tobytes() == b.tobytes(), "state identity")
        continuation_checks += 4
        same(numeric.scores(), batch["scores"], "numeric result")
        same(raw.scores(), batch["scores"], "raw result")
        finals.update(full.scores().astype("<f8").tobytes())
        flat = FlatStream().feed_scores(x).scores()
        same(flat, state_scores(x, MODEL, "flat")[0], "static pool")
        pred.append(select(full.scores()))
        compact.append(select(flat))
        correct += int(pred[-1] == label)
        rejected += int(pred[-1] < 0)
        check(hits == batch["hia_theta_calls"] == n*378, "native-call count")
        count += n
        calls += hits
        maxlen = max(n, maxlen)
    fingerprints = {}
    for name, vector in (("hia48", pred), ("flat", compact)):
        value = digest(np.array(vector, dtype="i1").tobytes())
        check(value == expected["arms"][name]["predicted_sha256"], "prediction ID")
        fingerprints[name] = value
    check(count == expected["tokens"] and calls == expected["calls"], "manifest counts")
    return {"rows": len(rows), "prefixes": count, "max_tokens": maxlen,
            "matching_final_coordinates_per_path": len(rows)*N, "prefix_coordinates": count*N,
            "snapshot_roundtrips": continuation_checks, "hia_calls_per_complete_evaluation": calls,
            "correct": correct, "rejected": rejected, "predictions": fingerprints,
            "prefix_f64_sha256": prefixes.hexdigest(), "scores_f64_sha256": finals.hexdigest()}


def synthetic(n):
    i, j = np.indices((n, N))
    return (((13*i+17*j+i*j) % 129)/8.)*((3*i+11*j) % 7 < 2)


def long_streams():
    checks = []
    for n in (1, 4, 31, 511, 512, 513, 4096):
        x = synthetic(n)
        values, hits = oracle(x)
        if n <= 512:
            same(values[-1], state_scores(x, MODEL, "hia48")[0], "length-limited reference")
        else:
            try:
                state_scores(x, MODEL, "hia48")
            except ValueError:
                pass
            else:
                raise ValueError("expected upstream length limit")
        s = IntentStream(extended=n>512)
        for i, row in enumerate(x):
            s.feed_score(row)
            if i in {0, n//2, n-1}:
                s = clone(s)
            same(s.scores(), values[i], "long prefix")
        check(hits == s.theta.native_calls == n*378, "long calls")
        checks.append({"n": n, "reference": "route.state_scores" if n <= 512 else "extended materialization",
                       "snapshot_bytes": len(s.snapshot()), "array_bytes": s.array_bytes,
                       "calls": hits, "final_sha256": digest(s.scores().astype("<f8").tobytes())})
    # An extended text, built only from the frozen addressing dictionary.
    words = (["will", "it", "be", "weather", "007", "play", "add", "to", "my", "playlist"]*103)[:1024]
    s = IntentStream(extended=True)
    for f in range(0, len(words), 17):
        s.feed_words(words[f:f+17])
        s = clone(s)
    text = " ".join(words)
    t = IntentStream(extended=True)
    for f in range(0, len(text), 13):
        t.feed_text(text[f:f+13])
    check(t.finish().result() == s.result(), "long dictionary continuation")
    # Materialize only in this verifier, respecting phrases crossing block boundaries.
    x = drive(" ".join(words[:512]), MODEL)
    y = drive(" ".join(words[509:900]), MODEL)[3:]
    z = drive(" ".join(words[897:]), MODEL)[3:]
    expected = oracle(np.vstack([x, y, z]))[0]
    same(s.scores(), expected[-1], "long dictionary reference")
    return checks


def rejected(fn):
    try:
        fn()
    except ValueError:
        return
    raise ValueError("invalid input accepted")


def boundaries():
    examples = ["cinéplex", "CINE\u0301PLEX", "will it be?", "2ßK５.", "fiﬂm",
                "to my playlist!", "A"*16384, "\u00a0add-to,playlist", "movie123theater",
                "℀", "℅", "㏂"]
    restored = 0
    for text in examples:
        obj = IntentStream()
        for j, c in enumerate(text):
            obj.feed_text(c)
            if j in (0, 1, 2, len(text)//2, len(text)-1):
                obj = clone(obj)
                restored += 1
        check(obj.finish().result() == route(text), "unicode boundary")
    # Test every dictionary phrase as a continuation from an unrelated suffix.
    count = 0
    for phrase in MODEL["lexicon"]:
        words = ("xxx "+phrase).split()
        x = drive(" ".join(words), MODEL)
        s = IntentStream()
        for i, w in enumerate(words):
            same(s.feed_word(w), x[i], "phrase address")
        count += 1
    clean = IntentStream().feed_text("to my play")
    blob = clean.snapshot()
    def invalid_field(index, value):
        fields = list(HEADER.unpack_from(blob))
        fields[index] = value
        payload = HEADER.pack(*fields)+blob[HEADER.size:-32]
        return payload + sha256(payload).digest()
    def invalid_state():
        body = bytearray(blob[:-32])
        body[HEADER.size:HEADER.size+8] = np.array([np.nan], dtype="<f8").tobytes()
        return bytes(body)+sha256(body).digest()
    checks = [
        lambda: IntentStream.restore(blob[:-1]),
        lambda: IntentStream.restore(blob[:-1]+bytes([blob[-1]^1])),
        lambda: IntentStream.restore(invalid_field(1, b"0"*32)),
        lambda: IntentStream.restore(invalid_field(6, 1)),
        lambda: IntentStream.restore(invalid_field(8, len(WORD_IDS)+1)),
        lambda: IntentStream.restore(invalid_field(10, -5)),
        lambda: IntentStream.restore(invalid_state()),
        lambda: IntentStream().result(),
        lambda: IntentStream().feed_text("!").finish(),
        lambda: IntentStream().feed_text("a"*16385),
        lambda: IntentStream().feed_words(["a"]*513),
        lambda: IntentStream().feed_text("abc").result(),
        lambda: IntentStream().feed_word("two words"),
        lambda: IntentStream().feed_word("A"),
        lambda: IntentStream().feed_scores([np.full(7, -1)]),
        lambda: IntentStream().feed_scores([np.full(7, np.inf)]),
        lambda: IntentStream().feed_scores([np.full(8, 1)]),
        lambda: IntentStream().feed_words(["a"]).feed_text("book"),
        lambda: IntentStream().feed_words(["a"]).finish().feed_word("cloud"),
    ]
    for fn in checks:
        rejected(fn)
    original = clean.snapshot()
    a, b = clone(clean), clone(clean)
    a.feed_text("list").finish()
    b.feed_text("ing").finish()
    check(a.result() != b.result() and clean.snapshot() == original, "independent restored branches")
    return {"all_phrases": count, "text_cases": len(examples), "partial_restores": restored,
            "invalid_rejected": len(checks), "independent_clones": True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path)
    parser.add_argument("--save", type=Path)
    args = parser.parse_args()
    report = {"source": {**PINS, **INPUT_PINS,
                         "online.py": digest((HERE/"online.py").read_bytes()),
                         "verify.py": digest(Path(__file__).read_bytes())},
              "state_profile": _identity().hex(), "boundary": boundaries(),
              "long": long_streams(), "validation": validation(args.data)}
    data = (json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2)+"\n").encode()
    if args.save:
        with args.save.open("xb") as f:
            f.write(data)
    else:
        check((HERE/"RESULTS.json").read_bytes() == data, "validation replay")
    print("Verified word, text and numeric streams, checkpoints, validation and extended prefixes.")


if __name__ == "__main__":
    main()
