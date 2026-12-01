"""Appended to the original experiment and immutable fixture by build_gpu_replay.py."""

def pack(a):
    raw = a.detach().contiguous().cpu().numpy().tobytes()
    return {"shape":list(a.shape), "dtype":str(a.detach().cpu().numpy().dtype),
            "sha256":hashlib.sha256(raw).hexdigest(),
            "data":base64.b64encode(zlib.compress(raw,9)).decode()}


def trace_hits(net, inputs):
    x = net.embed(inputs).sigmoid()
    p = x * (len(net.table) - 1)
    i = p.long().clamp(max=len(net.table)-2)
    equity, loss = net.table[i].lerp(net.table[i+1], (p-i).unsqueeze(-1)).unbind(-1)
    drive = .15 + 1.7 * torch.sigmoid(F.softplus(net.gain[1])*loss - F.softplus(net.gain[0])*equity)
    voltage = torch.zeros_like(drive[:,0])
    hits = torch.zeros(len(inputs), dtype=torch.int64, device=inputs.device)
    for d in drive.unbind(1):
        free = d + (voltage - d)*exp(-.2)
        hit = free >= .5
        dh = torch.where(hit, d, torch.ones_like(d))
        vh = torch.where(hit, voltage, torch.zeros_like(d))
        residual = .2 - torch.log((dh-vh)/(dh-.5))
        voltage = torch.where(hit,-dh*torch.expm1(-residual),free)
        hits += hit.sum(1)
    return hits


def frozen_replay(device="cuda"):
    if device == "cuda" and not torch.cuda.is_available():
        raise RuntimeError("Assigned CUDA hardware required")
    torch.set_num_threads(1)
    started = time.perf_counter()
    raw = zlib.decompress(base64.b64decode(PAYLOAD))
    model = zlib.decompress(base64.b64decode(MODEL))
    assert hashlib.sha256(raw).hexdigest() == FIXTURE_PIN
    assert hashlib.sha256(model).hexdigest() == MODEL_PIN and len(model) == 10664
    assert model[:8] == b"HCSNPD01"
    floats = np.frombuffer(model[8:],dtype="<f4")
    fixture = np.load(io.BytesIO(raw))
    packed = torch.from_numpy(floats.copy()).to(device)
    mean, sd = packed[:2], packed[2:4]
    table = packed[4:2054].reshape(1025,2)
    assert torch.equal(table,torch.from_numpy(fixture["native"]).to(device))
    model = Net("phase",table).to(device).eval()
    named = dict(model.named_parameters())
    keys = ("embed.weight","embed.bias","gain","head.weight","head.bias")
    assert set(keys) == set(named)
    index = 2054
    train = torch.from_numpy(fixture["x"]).to(device).float().reshape(-1,8,2)
    official_mean, official_sd = train.mean((0,1)), train.std((0,1),unbiased=False)
    test = torch.from_numpy(fixture["xt"]).to(device).float().reshape(-1,8,2)
    labels = torch.from_numpy(fixture["yt"]).to(device)
    with torch.inference_mode():
        for k in keys:
            weight = named[k]
            weight.copy_(packed[index:index+weight.numel()].reshape(weight.shape))
            index += weight.numel()
        assert index == len(packed)
        def run(m,s):
            normal = (test-m)/s
            logits = torch.cat([model(batch) for batch in normal.split(512)])
            hits = torch.cat([trace_hits(model,batch) for batch in normal.split(512)])
            return {"logits":pack(logits), "spikes":pack(hits.to(torch.int16)),
                    "correct":int((logits.argmax(1)==labels).sum()),
                    "correct_by_record":pack((logits.argmax(1)==labels).to(torch.uint8)),
                    "classes":pack(logits.argmax(1).to(torch.uint8)),
                    "first25_device_separate_batch":pack(model(normal[:25]))}
        data = run(official_mean,official_sd)
        same = torch.equal(mean,official_mean) and torch.equal(sd,official_sd)
        extra = None if same else run(mean,sd)
    result = {"schema":"hepta-pen-frozen-replay-v1","model_sha256":MODEL_PIN,"fixture_sha256":FIXTURE_PIN,
              "device":device, "device_name":torch.cuda.get_device_name(0) if device=="cuda" else "CPU",
              "torch":str(torch.__version__), "test_records":len(test),"torch_cpu_threads":torch.get_num_threads(),
              "training_normalization_matches_exported":same,"training_mean":official_mean.tolist(),
              "training_sd":official_sd.tolist(),"original":data,"exported_norm_if_different":extra,
              "seconds":time.perf_counter()-started}
    Path("result.json").write_text(json.dumps(result,allow_nan=False,separators=(",",":")))


if __name__ == "__main__":
    frozen_replay()
