"""Run the fixed chapter comparison using only the pinned upstream models.

Invoke with the upstream checkout, PG11 path, and a fresh private directory.
All generated text and model weights stay outside the repository.
"""
from hashlib import sha256
import json
from pathlib import Path
import sys
from types import SimpleNamespace

PLAN = "f6eb2b4ef6ff2fe4480875e12e6e6a8f47d9a132"
BASE = "8f4aadcf5c1780b47d1be3b2ade05eb9bec30194"
FOLDER = "research/ndu_portfolio_continuation_20261229/natural_inputs"
MANIFEST = "070567ab3f1739a04f658d4eba1ab80cb564b727749f1296cfd5d0a7539dae85"
BOOK = "01b38ea4c710a84bc18d0bd41271a5a1a92b94e97b2812f4dece97d4a694725e"
SEEDS = (2931,2932,2933,2934)
ARMS = ("default","range_only","duration_spectrum","gru")
SET = dict(steps=400,eval_every=100,width=32,layers=2,batch=8,length=64,beta=2.,
           lr=.003,generate_bytes=64)
HERE = Path(__file__).resolve().parent


def check(condition,message):
    if not condition:
        raise ValueError(message)


def digest(path):
    return sha256(Path(path).read_bytes()).hexdigest()


def save(path,record):
    with path.open("x") as f:
        print(json.dumps(record,sort_keys=True,separators=(",",":"),allow_nan=False),file=f)


def pin(repo,book):
    folder = repo/FOLDER
    freeze = folder/"MEMORY_RUN_FREEZE.json"
    check(digest(freeze)==MANIFEST and digest(book)==BOOK,"source")
    spec = json.loads(freeze.read_bytes())
    for k,item in spec["source_identities"].items():
        path = book if k=="private_input/pg11.txt" else repo/k.removeprefix("science_repo/")
        check(path.stat().st_size==item["bytes"] and digest(path)==item["sha256"],k)
    sys.path.insert(0,str(folder))
    return folder


def setup(repo,book):
    folder = pin(repo,book)
    import torch
    import corpus
    import memory_profiles
    import text_models
    import train_text
    import decode
    for module in (corpus,memory_profiles,text_models,train_text,decode):
        check(Path(module.__file__).resolve()==folder/(module.__name__+".py"),"module")
    torch.set_num_threads(2)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    chapters,meta = corpus.load_book(book,BOOK)
    return chapters,meta,text_models.hcsn_types(repo)


def windows(chapters,seed):
    import numpy as np
    from corpus import sample_batch,SPLITS
    rng = np.random.default_rng(seed+100000)
    for _ in range(400):
        x,y = sample_batch(chapters,SPLITS["train"],rng,8,64)
        check(np.array_equal(x[:,1:],y[:,:-1]),"continuity")
        yield np.column_stack((x,y[:,-1])).astype(np.uint8)


def window_id(chapters,seed):
    h = sha256()
    for w in windows(chapters,seed):
        h.update(w.tobytes())
    return h.hexdigest()


def brief(r):
    x = r["test"]
    return dict(name=r["arm"].removesuffix("_mean"),seed=r["seed"],params=r["parameters"],
                best=r["selected_step"],bytes=r["checkpoint_bytes"],weights=r["checkpoint_sha256"],
                gradient=r["first_update_gradient"]["all_three_groups_receive_gradient"],
                changed=r["selected_parameter_change"]["all_three_groups_changed"],
                updates=r["train_token_updates"],seconds=r["elapsed_seconds"],
                validation=[[e["step"],e["validation"]["nll_nats_per_byte"]]
                            for e in r["validation_history"]],
                nll=x["nll_nats_per_byte"],risk=x["chunk_entropic_risk_nats"],
                targets=x["target_bytes"],generation=[dict(size=p["generated_bytes"],
                sha=p["generated_sha256"],seed=p["sample_seed"],
                err=p["full_vs_chunked_prompt_max_abs_logit_error"],
                different=p["unique_output_bytes"],replacement=p["utf8_replacement_characters"])
                for p in r["generations"]])


def fit(repo,book,out):
    check(out!=repo and repo not in out.parents,"private output")
    out.mkdir(mode=0o700)
    chapters,meta,classes = setup(repo,book)
    from memory_profiles import create_profile
    from text_models import GRULanguageModel
    from train_text import train_arm
    import torch
    import numpy as np
    settings = SimpleNamespace(**SET)
    rows = []
    for i,seed in enumerate(SEEDS):
        stream = window_id(chapters,seed)
        for profile in ARMS[i:]+ARMS[:i]:
            name = profile+"_mean"
            config = {}
            def make():
                if profile=="gru":
                    return GRULanguageModel(32,2)
                instance,record = create_profile(classes,profile,seed,32,2)
                config.update(record)
                return instance
            arm = train_arm(make,name,seed,chapters,settings,out)
            if config:
                config["checkpoint_sha256"] = arm["checkpoint_sha256"]
                save(out/f"{name}_{seed}_config.json",config)
            row = dict(brief(arm),windows=stream,config=config.get("configuration_sha256"))
            check(row["best"]==min(row["validation"],key=lambda pair:pair[1])[0],"selection")
            check(row["updates"]==204800 and row["targets"]==23638,"coverage")
            rows.append(row)
            print("finished",profile,seed,row["best"],row["nll"],row["seconds"],flush=True)
    pin(repo,book)
    report = dict(plan=PLAN,base=BASE,manifest=MANIFEST,book=BOOK,
                  script=digest(Path(__file__)),settings=SET,torch=torch.__version__,
                  numpy=np.__version__,chapter_ids=[c["sha256"] for c in meta["chapters"]],
                  rows=rows,production=False,settlement=False)
    save(out/"chapter_train.json",report)


if __name__=="__main__":
    fit(*(Path(a).resolve() for a in sys.argv[1:]))
