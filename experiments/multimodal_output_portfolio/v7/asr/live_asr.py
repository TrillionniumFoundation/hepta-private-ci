"""Compute both ASR stages from MPEG, make a fresh batch allocation and emit actual files.
Use the registered GRID source directory as cwd. No stored ASR scores enter routing.
"""
if "Process" not in globals():
    from replay_asr import SETS, setup, kernel, pcm, require, sha, clock
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from joint import torch, np, F, json, hashlib, random, Process
    from split_control import route
    from deliver import quota, pack, unpack, assess

PINS = ("8620e90508afd92a1a07c2e2653fd5ff9821c4577bad15f5cec38cee39871a1c",
        "fc7e43b98b23e207aac79a5804345dda75783c01f497afe41887c19a7e174152",
        "3f4a86220140a4c52244e06de61d776f58e93a5575833d8692eea33cab67e31d")


def inputs(root, items):
    rows, files, commands = [], [], []
    for item in items:
        file = root/"PACKETS"/item["packet"]
        require(sha(file) == item["sha256"], "packet")
        files.append(file)
        with np.load(file, allow_pickle=False) as z:
            token = int(z["public_tokens"][0])-1
            commands.append(("bin", "lay", "place", "set")[token])
            rows.append([token, z["public_audio"], z["public_image"]/255, z["public_video"]/255])
    tok, a, im, v = [torch.from_numpy(np.stack(x)) for x in zip(*rows)]
    feat = torch.cat((F.one_hot(tok.long(), 4), a.flatten(1), im.flatten(1), v.flatten(1)), 1).double()
    return feat, im, commands, files


@torch.inference_mode()
def live(models, out):
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    files = (models/"net-19931-0.pt", models/"control/control-19931.pt", models/"delivery/plan.json")
    require(tuple(map(sha, files[:2])) == PINS[:2], "model digest")
    out.mkdir(exist_ok=False)
    net, labels, backend = setup()
    filt = kernel()
    torch.set_default_dtype(torch.float64)
    model = Process()
    model.load_state_dict(torch.load(files[0], map_location="cpu", weights_only=True)["model"])
    model.eval()
    params = torch.load(files[1], map_location="cpu", weights_only=True)
    result = dict(pins=PINS, torch=str(torch.__version__), threads=1)
    for split, (part, _, n) in SETS.items():
        root = Path(part)
        items = json.loads((root/"PACKETS.json").read_bytes())["cases"]
        require(len(items) == n, "count")
        feat, im, commands, sources = inputs(root, items)
        stages = []

        def compute(t, ids):
            start = clock()
            probs = []
            for k, j in enumerate(ids):
                row = items[j]
                src = root/"originals"/row["speaker"]/(row["stem"]+".mpg")
                require(sha(src) == row["original_video_sha256"], "MPEG")
                head = pcm(src, row, t)
                wave = torch.from_numpy(head.astype("float32")/32768.)
                samples = F.conv1d(F.pad(wave[None, None], (17, 458)), filt, stride=441)
                clip = samples.transpose(1, 2).reshape(1, -1)[:, :int(t*16000)]
                logits, _ = net(clip)
                logp = logits[0].double().log_softmax(-1).numpy()
                if t == 1.:
                    masses, _ = backend.censored_ctc_tree.grid(labels, commands[j]).run(logp)
                else:
                    masses, _ = backend.ctc_prefix_events.grid_law(logp, labels, commands[j])
                law = np.exp(masses - np.logaddexp.reduce(masses))
                require(abs(law.sum()-1.) < 1.e-10, "law")
                probs.append(law)
                if (k+1)%32 == 0:
                    print(split, t, k+1, round(clock()-start, 3), flush=True)
            stages.append(dict(seconds=t, calls=len(ids), elapsed=clock()-start))
            return torch.from_numpy(np.stack(probs))

        early = compute(1., list(range(n)))
        chosen = quota(route(model, params, feat, early), random.Random(354901+n))
        require(all(sum(chosen[i:i+32]) == 16 for i in range(0, n, 32)), "quota")
        ids = [j for j, bit in enumerate(chosen) if bit]
        state, _ = model.init(feat, early)
        probs, a, i, v = model.emit(state, im, early, 0)
        late = compute(1.5, ids)
        refreshed = model.emit(tuple(y[ids] for y in state), im[ids], late, 1)
        probs[ids] = refreshed[0]
        draw = torch.Generator().manual_seed(723617+n)
        text = torch.multinomial(probs, 1, generator=draw)[:, 0]
        audio = (a*32768).round().clamp(-32768, 32767).numpy().astype("<i2")
        pixels = lambda y: (255*y).round().byte().movedim(-3, -1).numpy()
        payload = zip(text.tolist(), audio, pixels(i), pixels(v), strict=True)
        summary, media = hashlib.sha256(), hashlib.sha256()
        records = []
        for j, packet in enumerate(payload):
            path = out/split/str(j)
            checks = pack(path, packet)
            summary.update("".join(checks).encode())
            media.update("".join(checks[1:]).encode())
            observed = unpack(path)
            require(all(np.array_equal(x, y) for x, y in zip(observed, packet, strict=True)), "round trip")
            records.append(observed)
        # No reference decisions or outputs are used until fresh delivery is complete.
        before = models/"delivery"/split/"learned"
        require(sha(files[2]) == PINS[2], "plan digest")
        plan = json.loads(files[2].read_bytes())[split]["learned"]
        changed = np.zeros(4, dtype=int)
        for j, record in enumerate(records):
            original = unpack(before/str(j))
            changed += np.array([not np.array_equal(x, y) for x, y in zip(record, original, strict=True)])
        result[split] = dict(stages=stages, changed_output_rows=changed.tolist(),
            changed_routes=sum(a != b for a, b in zip(chosen, plan, strict=True)), files=4*n,
            bundle_sha256=summary.hexdigest(), media_sha256=media.hexdigest(), **assess(records, sources))
    msg = json.dumps(result, separators=(",", ":"), allow_nan=False)
    (out/"results.json").write_text(msg)
    print(msg, flush=True)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("assertions required")
    live(*map(Path, sys.argv[1:]))
