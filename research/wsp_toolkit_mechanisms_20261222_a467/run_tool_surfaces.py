"""Exercise nine public tool surfaces on an owned synthetic fixture.

Fixture dimensions and tokenizer follow the upstream MIT-licensed test. This
independent integration test does not install, emulate, or claim agent_guard.
"""
import base64
from hashlib import sha256
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time

import numpy as np

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "surface_fixture_v1"


def save(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, sort_keys=True, indent=2)
        stream.write("\n")


def main():
    OUT.mkdir()
    started, cpu = time.monotonic(), time.process_time()
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    rng = np.random.default_rng(7)
    d, width = 32, 64
    tensors = {"model.embed_tokens.weight": rng.normal(0, 0.5, (128,d)).astype(np.float32),
               "model.lm_head.weight": rng.normal(0, 0.2, (128,d)).astype(np.float32)}
    for layer in range(2):
        prefix = "model.layers.%d." % layer
        tensors[prefix+"post_attention_layernorm.weight"] = rng.normal(0, 0.1, d).astype(np.float32)
        for name, shape in (("mlp.gate_proj", (width,d)), ("mlp.up_proj", (width,d)),
                            ("mlp.down_proj", (d,width)), ("self_attn.q_proj", (d,d)),
                            ("self_attn.k_proj", (d,d)), ("self_attn.v_proj", (d,d)),
                            ("self_attn.o_proj", (d,d))):
            tensors[prefix+name+".weight"] = rng.normal(0, 0.2, shape).astype(np.float32)
    weights = OUT / "transformer.npz"
    np.savez(weights, **tensors)
    save(OUT / "tokenizer.json", {"added_tokens": [{"id":7,"content":"<special_stop>","special":True}],
                                 "model":{"type":"BPE","vocab":{"hello":3,"Ġworld":5,"yes":9}}})
    w1 = rng.normal(0, .4, (12,8)).astype(np.float32)
    b1 = rng.normal(0, .2, 12).astype(np.float32)
    w1[0], b1[0] = -np.abs(w1[0])-.5, -1
    mlp = OUT / "mlp.npz"
    np.savez(mlp, W1=w1, b1=b1, W2=rng.normal(0,.4,(6,12)).astype(np.float32),
             b2=rng.normal(0,.2,6).astype(np.float32), W3=rng.normal(0,.4,(1,6)).astype(np.float32),
             b3=np.zeros(1,dtype=np.float32))
    shift = rng.normal(size=d).astype(np.float32)
    shift /= np.linalg.norm(shift)
    for name, offset in (("pos",2.5),("neg",0.0),("bg",-.1)):
        rows, index = [], []
        for layer in range(2):
            matrix = rng.normal(0,.4,(6,d)).astype(np.float16)+np.float16(offset)*shift.astype(np.float16)
            rows.extend(matrix)
            index.extend({"text":i,"range":0,"layer":layer,"tokens":12} for i in range(6))
        matrix = np.stack(rows).astype(np.float16)
        save(OUT/(name+".json"), {"result":{"shape":list(matrix.shape),"dtype":"float16",
             "data_b64":base64.b64encode(matrix.tobytes()).decode(),"index":index}})
    w, p, n, b = map(str, (weights, OUT/"pos.json", OUT/"neg.json", OUT/"bg.json"))
    checkpoint_files = [weights,mlp,OUT/"pos.json",OUT/"neg.json",OUT/"bg.json",OUT/"tokenizer.json"]
    commands = [
        ["inspect","--weights",w,"--filter","mlp","--limit","10"],
        ["forensics","--weights",w,"--mode","rope","--head-dim","8","--top-k","4"],
        ["rank-layers","--weights",w,"--pos",p,"--neg",n,"--bg",b,"--zero-centered-norm"],
        ["rank1-steer","--weights",w,"--pos",p,"--neg",n,"--bg",b,"--layer","1",
         "--target-text","<special_stop>","--zero-centered-norm","--out",str(OUT/"cli_steer.npz")],
        ["head-patch","--weights",w,"--param","model.layers.0.self_attn.o_proj.weight",
         "--heads","1","--n-heads","4","--head-dim","8","--out",str(OUT/"cli_head.npz")],
        ["crown-prune","--weights",str(mlp),"--out",str(OUT/"cli_dead.npz")],
        ["migrate-outliers","--weights",w,"--mode","norm_to_mlp","--out",str(OUT/"cli_migrate.npz")],
        ["obs-prune","--weights",w,"--params","model.layers.0.mlp.down_proj.weight","--out",str(OUT/"cli_obs.npz")],
        ["check-patch","--weights",w,"--delta",str(OUT/"cli_steer.npz"),"--max-rank","1"]]
    env = {**os.environ, "PYTHONPATH":str(ROOT/"upstream/src"),
           "OPENBLAS_NUM_THREADS":"1","OMP_NUM_THREADS":"1","PYTHONDONTWRITEBYTECODE":"1"}
    save(OUT/"PROTOCOL.json", {"schema":"hepta.wsp.toolkit-surface.v1",
        "upstream_commit":"ca2afba7a241038b22952af3921e6131fb4e285f",
        "source_sha256":sha256(Path(__file__).read_bytes()).hexdigest(),
        "fixture_seed":7,"fixture_dimensions":[32,64,4,8],"guard_installed":False,
        "source_files":{q.name:{"bytes":q.stat().st_size,"sha256":sha256(q.read_bytes()).hexdigest()}
                        for q in checkpoint_files},"cli_commands":commands})
    results = []
    for cmd in commands:
        start = time.monotonic()
        run = subprocess.run([sys.executable,"-B","-m","wsp_toolkit.cli",*cmd],
                             env=env,capture_output=True,text=True,timeout=60)
        row = {"command":cmd[0],"returncode":run.returncode,"wall_seconds":time.monotonic()-start,
               "stdout":run.stdout,"stderr":run.stderr}
        save(OUT/("cli_"+cmd[0]+".json"), row)
        assert run.returncode == 0, row
        parsed = json.loads(run.stdout)
        if cmd[0] == "crown-prune":assert parsed["crown_total_dead"] >= 1
        if cmd[0] == "check-patch":assert parsed["ok"] and parsed["within_rank_budget"]
        if cmd[0] == "rank1-steer":assert parsed["target_source"] == "token_text:'<special_stop>'->id:7"
        results.append({k:row[k] for k in ("command","returncode","wall_seconds")})
    calls = [
        ("wsp_inspect_weights",{"weights_path":w,"limit":8}),
        ("wsp_static_forensics",{"weights_path":w,"mode":"rope","head_dim":8,"top_k":4}),
        ("wsp_rank_layers",{"weights_path":w,"pos_path":p,"neg_path":n}),
        ("wsp_rank1_residual_steer",{"weights_path":w,"pos_path":p,"neg_path":n,"bg_path":b,
            "layer":1,"target_text":"yes","zero_centered_norm":True,"out_path":str(OUT/"mcp_steer.npz")}),
        ("wsp_attention_head_patch",{"weights_path":w,"param":"model.layers.0.self_attn.o_proj.weight",
            "heads":[1],"n_heads":4,"head_dim":8,"out_path":str(OUT/"mcp_head.npz")}),
        ("wsp_crown_dead_prune",{"weights_path":str(mlp),"out_path":str(OUT/"mcp_dead.npz")}),
        ("wsp_migrate_outliers",{"weights_path":w,"mode":"norm_to_mlp","out_path":str(OUT/"mcp_migrate.npz")}),
        ("wsp_obs_prune",{"weights_path":w,"params":["model.layers.0.mlp.down_proj.weight"],"out_path":str(OUT/"mcp_obs.npz")}),
        ("wsp_check_patch",{"weights_path":w,"delta_path":str(OUT/"mcp_steer.npz"),"max_rank":1})]
    requests = [{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2024-11-05"}},
                {"jsonrpc":"2.0","method":"notifications/initialized"},
                {"jsonrpc":"2.0","id":2,"method":"tools/list","params":{}}]
    requests += [{"jsonrpc":"2.0","id":i+3,"method":"tools/call","params":{"name":name,"arguments":args}}
                 for i,(name,args) in enumerate(calls)]
    run = subprocess.run([sys.executable,"-B","-m","wsp_toolkit.mcp_server"],env=env,
        input="\n".join(json.dumps(v) for v in requests)+"\n",capture_output=True,text=True,timeout=60)
    save(OUT/"MCP_RESPONSE.json", {"returncode":run.returncode,"stdout":run.stdout,"stderr":run.stderr})
    replies = [json.loads(line) for line in run.stdout.splitlines() if line.strip()]
    assert run.returncode == 0 and len(replies) == 11 and len(replies[1]["result"]["tools"]) == 9
    assert all(reply["result"]["isError"] is False for reply in replies[2:])
    assert json.loads(replies[-1]["result"]["content"][0]["text"])["ok"] is True
    sys.path.insert(0,str(ROOT/"upstream/src"))
    from wsp_toolkit.tool_ops import tool_check_patch
    negatives = []
    param = "model.layers.0.mlp.up_proj.weight"
    for name, key, value in (("unknown_key","absent.weight",np.zeros((2,2),np.float32)),
                             ("wrong_shape",param,np.zeros((2,2),np.float32)),
                             ("nonfinite",param,np.full((64,32),np.nan,np.float32))):
        path = OUT/(name+".npz")
        np.savez(path,**{key:value})
        try:
            check = tool_check_patch(str(path),w,max_rank=1)
            rejected = check["ok"] is False
            negatives.append({"case":name,"rejected":rejected,"result":check})
        except Exception as error:
            negatives.append({"case":name,"rejected":True,"error":type(error).__name__,"message":str(error)})
        assert negatives[-1]["rejected"]
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    result = {"schema":"hepta.wsp.toolkit-surface-result.v1","cli":results,
        "mcp_tools_executed":[name for name,_args in calls],"negative_checks":negatives,
        "guard_compliance_reproduced":False,"full_paper_reproduction":False,
        "cpu_seconds_parent":time.process_time()-cpu,
        "cpu_seconds_children":after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime,
        "wall_seconds":time.monotonic()-started,"child_max_rss_kib":after.ru_maxrss,
        "upstream_code_modified":False,"fixture_total_bytes":sum(q.stat().st_size for q in OUT.iterdir() if q.is_file())}
    save(OUT/"RESULT.json",result)
    print(json.dumps({k:v for k,v in result.items() if k not in ("negative_checks","cli")},sort_keys=True))


if __name__ == "__main__":
    main()
