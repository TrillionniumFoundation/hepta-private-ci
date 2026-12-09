"""Measure full country-name conditional likelihoods in a real causal model."""
from pathlib import Path
import hashlib
import json
import os
import resource
import sys
import time

from tools_table import database, deterministic, evidence, render

ROOT = Path(__file__).resolve().parent


def emit(path, record, append=False):
    with path.open("a" if append else "w") as stream:
        if append:
            stream.write(json.dumps(record, sort_keys=True, ensure_ascii=False) + "\n")
        else:
            json.dump(record, stream, indent=2, sort_keys=True, ensure_ascii=False)
            stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())


def verify_assets(path):
    manifest = json.loads((ROOT / "model-pin.json").read_text())
    seen = {}
    for entry in manifest["files"]:
        name = entry["filename"]
        if name in ("LICENSE", "README.md"):
            continue
        item = path / name
        if not item.is_file() or item.stat().st_size != entry["bytes"]:
            raise ValueError(f"Original functional asset size mismatch: {name}")
        with item.open("rb") as stream:
            actual = hashlib.file_digest(stream, "sha256").hexdigest()
        if actual != entry["sha256"]:
            raise ValueError(f"Original functional asset hash mismatch: {name}")
        seen[name] = actual
    assert len(seen) == 7
    return seen


def run(weights, output):
    output.mkdir()
    wall0, cpu0 = time.monotonic(), time.process_time()
    journal = output / "operations.jsonl"
    assets = verify_assets(weights)
    emit(journal, {"event": "assets_verified", "files": assets}, True)
    import torch
    import transformers
    from transformers import AutoModelForCausalLM, AutoTokenizer
    torch.set_num_threads(2)
    torch.set_num_interop_threads(1)
    torch.manual_seed(82407)
    tokenizer = AutoTokenizer.from_pretrained(weights, local_files_only=True, trust_remote_code=False)
    network = AutoModelForCausalLM.from_pretrained(
        weights, local_files_only=True, trust_remote_code=False, dtype=torch.float32,
        attn_implementation="eager").to("cpu").eval()
    assert network.config.model_type == "qwen3" and network.config.hidden_size == 1024
    end = tokenizer.convert_tokens_to_ids("<|im_end|>")
    assert tokenizer.convert_ids_to_tokens(end) == "<|im_end|>"
    pad = tokenizer.pad_token_id
    assert isinstance(pad, int)
    calls = {"model": 0, "head": 0}
    def count_module(*args):
        calls["model"] += 1
    def count_head(*args):
        calls["head"] += 1
    model_hook = network.register_forward_hook(count_module)
    head_hook = network.lm_head.register_forward_hook(count_head)
    emit(output / "environment.json", {
        "python": sys.version, "torch":torch.__version__, "transformers":transformers.__version__,
        "device":"cpu", "dtype":str(network.dtype), "threads":torch.get_num_threads(),
        "model":type(network).__name__, "head":type(network.lm_head).__name__,
        "tied_embeddings":network.lm_head.weight.data_ptr() == network.model.embed_tokens.weight.data_ptr(),
        "end_of_turn":end, "pad":pad, "verified_assets":assets,
        "sha_verification_import_and_load_s":time.monotonic()-wall0})
    costs = {"model_calls":0, "sequences":0, "input_tokens":0, "padded_tensor_tokens":0,
             "scored_continuation_tokens":0, "sql_reads":0, "sql_ns":0, "model_ns":0}
    conn = database(output / "source.sqlite")

    def score(key, order_id, state, messages, candidates):
        prompt = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True,
                                                enable_thinking=False)
        prefix = tokenizer.encode(prompt, add_special_tokens=False)
        suffixes = []
        for name in candidates:
            name_tokens = tokenizer.encode(name, add_special_tokens=False)
            assert tokenizer.encode(prompt + name, add_special_tokens=False) == prefix + name_tokens
            assert tokenizer.decode(name_tokens) == name
            suffixes.append(name_tokens + [end])
        longest = max(map(len, suffixes))
        assert 1 <= len(prefix) <= 360 and 2 <= longest <= 40
        # Right padding is masked. With a common prompt, the first retained
        # output position is exactly prefix[-1] for both rows in this batch.
        packed = [prefix + seq + [pad] * (longest - len(seq)) for seq in suffixes]
        masks = [[1] * (len(prefix) + len(seq)) + [0] * (longest - len(seq)) for seq in suffixes]
        ids = torch.tensor(packed, dtype=torch.long)
        mask = torch.tensor(masks, dtype=torch.long)
        before = dict(calls)
        identifying = {"id":key, "order":order_id, "state":state}
        emit(journal, {**identifying, "event":"begin", "batch":2}, True)
        started = time.monotonic_ns()
        cpu_start = time.process_time_ns()
        with torch.inference_mode():
            answer = network(input_ids=ids, attention_mask=mask, use_cache=False,
                             logits_to_keep=longest+1, return_dict=True)
            assert tuple(answer.logits.shape[:2]) == (2,longest+1)
            values = torch.log_softmax(answer.logits[:, :longest, :].float(), dim=-1)
            outcomes = {}
            for i, (name, seq) in enumerate(zip(candidates, suffixes)):
                index = torch.tensor(seq, dtype=torch.long).unsqueeze(1)
                scores = values[i, :len(seq)].gather(1,index).squeeze(1)
                assert torch.isfinite(scores).all()
                outcomes[name] = {"ids":seq, "logp":scores.tolist(),
                                  "mean":float(scores.double().mean()),
                                  "sum":float(scores.double().sum())}
            first_top = answer.logits[:,0,:].argmax(dim=-1).tolist()
        elapsed, cpu = time.monotonic_ns()-started, time.process_time_ns()-cpu_start
        assert calls == {k:v+1 for k,v in before.items()}
        true_tokens = 2*len(prefix)+sum(map(len,suffixes))
        costs["model_calls"] += 1
        costs["sequences"] += 2
        costs["input_tokens"] += true_tokens
        costs["padded_tensor_tokens"] += ids.numel()
        costs["scored_continuation_tokens"] += sum(map(len,suffixes))
        costs["model_ns"] += elapsed
        emit(journal, {**identifying, "event":"done", "calls":dict(calls), "input_tokens":true_tokens,
                       "elapsed_ns":elapsed}, True)
        return {"prompt":prompt,"context_sha256":hashlib.sha256(prompt.encode()).hexdigest(),
                "prefix_length":len(prefix),"sequences":2,"true_tokens":true_tokens,
                "padded_tokens":ids.numel(),"teacher_forced_scores":outcomes,
                "first_unrestricted_top_tokens":first_top,"wall_ns":elapsed,"cpu_ns":cpu}

    tasks = json.loads((ROOT / "tasks.json").read_text())
    for i, task in enumerate(tasks):
        reads = evidence(conn, task)
        costs["sql_reads"] += len(reads)
        costs["sql_ns"] += sum(t["ns"] for t in reads.values())
        item = {"task":task,"reads":reads,"deterministic":deterministic(reads,task["direction"]),
                "orders":{}}
        for order_id, order in [("canonical",task["display_order"]),("reverse",list(reversed(task["display_order"])))]:
            item["orders"][order_id] = {state:score(task["id"],order_id,state,render(task,order,state,reads),order)
                                        for state in ("null","initial","value","difference")}
        emit(output / "observations.jsonl", item, True)
        if (i+1)%4 == 0:
            print("completed",i+1,"cases",calls,"real tokens",costs["input_tokens"],flush=True)
    conn.close()
    model_hook.remove()
    head_hook.remove()
    assert calls == {"model":288,"head":288} and costs["sequences"]==576 and costs["sql_reads"]==108
    costs.update(hooks=calls,wall_s=time.monotonic()-wall0,cpu_s=time.process_time()-cpu0,
                 linux_peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    emit(output / "costs.json", costs)
    print(json.dumps(costs),flush=True)


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]))
