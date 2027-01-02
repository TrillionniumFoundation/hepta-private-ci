"""Generate MATH-500 answers for one pilot condition with vLLM. Runs on the GPU pod.

    python src/gen.py <condition> <model_dir> [--samples 1]     # pilot: the 100 pilot problems
    python src/gen.py <condition> <model_dir> --full             # registered run: 500 x 4, out/full/, resumable

Conditions follow the authors' code (exp8_math/code/evaluate.py at the pinned commit):
  think35    thinking on,  T 0.6, top_p 0.95, top_k 20, presence 1.5, max 32,768 tokens  (the post's protocol)
  nothink35  thinking off, T 0.7, top_p 0.8,  top_k 20, presence 1.5, max 8,192 tokens   (their unused setting)
The prompt is theirs: the problem, a newline, "Please reason step by step, and put your final answer within \\boxed{}."

Writes out/<condition>__<model tag>.jsonl (out/full/ for --full, assembled from 4 chunk files; one line per sample: id, text, n_tokens, finish_reason, and the character
length of the decoded text at 4,096 / 8,192 / 16,384 tokens, so shorter caps can be scored afterwards) and a
.timing.json beside it.
"""
import argparse
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
sys.path.insert(0, os.path.join(ROOT, "third_party", "lm_understand_logs"))
import mathqa as Q  # noqa: E402

SAMPLING = {
    "think35": ({"temperature": 0.6, "top_p": 0.95, "top_k": 20, "presence_penalty": 1.5, "max_tokens": 32768,
                 "seed": 0}, True),
    "nothink35": ({"temperature": 0.7, "top_p": 0.8, "top_k": 20, "presence_penalty": 1.5, "max_tokens": 8192,
                   "seed": 0}, False),
}
CAPS = (4096, 8192, 16384)
FULL_SAMPLES, FULL_CHUNK = 4, 125   # the registered run: 500 problems x 4 samples, resumable in 4 chunks


def generate(llm, tok, rows, sampling, samples):
    """One vLLM request per problem, n samples each. Returns the output lines and the token count."""
    from vllm import SamplingParams
    outs = llm.generate(rows["prompts"], SamplingParams(n=samples, **sampling))
    bad = sum(1 for o in outs for x in o.outputs if x.finish_reason not in ("stop", "length"))
    if bad:
        raise RuntimeError(f"{bad} generations ended without finishing or reaching max_tokens; not saved")
    lines, ntok = [], 0
    for r, o in zip(rows["rows"], outs):
        for k, x in enumerate(o.outputs):
            ids_ = list(x.token_ids)
            ntok += len(ids_)
            pref = {str(c): len(tok.decode(ids_[:c])) for c in CAPS if len(ids_) > c}
            lines.append(json.dumps({"id": r["unique_id"], "sample": k, "answer": r["answer"], "text": x.text,
                                     "n_tokens": len(ids_), "finish_reason": x.finish_reason,
                                     "prefix_chars": pref}) + "\n")
    return lines, ntok


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("condition", choices=sorted(SAMPLING))
    ap.add_argument("model_dir")
    ap.add_argument("--samples", type=int, default=1)
    ap.add_argument("--smoke", type=int, default=0,
                    help="first N pilot ids only, written to out/smoke/; a pipeline check, never scored")
    ap.add_argument("--full", action="store_true",
                    help=f"the registered run: all 500 problems, {FULL_SAMPLES} samples, in chunks of {FULL_CHUNK} "
                         "problems written to out/full/; resumes by skipping complete chunks; needs the registration")
    a = ap.parse_args()
    sampling, thinking = SAMPLING[a.condition]
    tag = os.path.basename(os.path.normpath(a.model_dir))
    if a.full:
        if not os.path.exists(os.path.join(ROOT, "data", "registration.txt")):
            sys.exit("data/registration.txt missing: the full run starts only after the OSF registration")
        a.samples = FULL_SAMPLES
        outdir = os.path.join(ROOT, "out", "full")
    else:
        outdir = os.path.join(ROOT, "out", "smoke") if a.smoke else os.path.join(ROOT, "out")
    os.makedirs(outdir, exist_ok=True)
    out = os.path.join(outdir, f"{a.condition}__{tag}.jsonl")
    if os.path.exists(out):
        sys.exit(f"{out} exists; move it aside to regenerate")

    # FlashInfer's top-k/top-p sampler must be JIT-compiled (ninja, nvcc), which the pod image lacks, and its prebuilt
    # kernels lag the installed FlashInfer; vLLM's own sampler applies the same top-k/top-p settings.
    os.environ.setdefault("VLLM_USE_FLASHINFER_SAMPLER", "0")
    from transformers import AutoTokenizer
    from vllm import LLM

    allrows = [json.loads(line) for line in open(os.path.join(ROOT, "data", "math500_test.jsonl"))]
    if a.full:
        rows = allrows                                   # file order, all 500
    else:
        ids = json.load(open(os.path.join(ROOT, "data", "pilot_ids.json")))["ids"]
        if a.smoke:
            ids = ids[:a.smoke]
        by = {r["unique_id"]: r for r in allrows}
        rows = [by[i] for i in ids]
    tok = AutoTokenizer.from_pretrained(a.model_dir)
    prompts = [tok.apply_chat_template([{"role": "user", "content": Q.build_prompt(r["problem"])}], tokenize=False,
                                       add_generation_prompt=True, enable_thinking=thinking) for r in rows]
    chunk = FULL_CHUNK if a.full else len(rows)
    parts = [(i // chunk, slice(i, i + chunk)) for i in range(0, len(rows), chunk)]
    partfile = lambda k: out.replace(".jsonl", f".part{k:02d}.jsonl")
    todo = [(k, sl) for k, sl in parts if not (a.full and os.path.exists(partfile(k)))]
    llm = LLM(model=a.model_dir, dtype="bfloat16", gpu_memory_utilization=0.85,
              max_model_len=sampling["max_tokens"] + 2048, seed=0) if todo else None
    secs = ntok = 0
    for k, sl in todo:
        t0 = time.time()
        lines, n = generate(llm, tok, {"rows": rows[sl], "prompts": prompts[sl]}, sampling, a.samples)
        dt = time.time() - t0
        secs, ntok = secs + dt, ntok + n
        if a.full:                                       # a complete chunk appears only by rename
            open(partfile(k) + ".tmp", "w").writelines(lines)
            os.replace(partfile(k) + ".tmp", partfile(k))
            print(f"chunk {k + 1} of {len(parts)}: {n:,} tokens in {dt:.0f} s ({n / dt:,.0f} tok/s)", flush=True)
        else:
            open(out, "w").writelines(lines)
    if a.full:
        with open(out, "w") as f:
            for k, _ in parts:
                f.writelines(open(partfile(k)))
    import torch
    import vllm
    json.dump({"condition": a.condition, "model_dir": a.model_dir, "problems": len(rows), "samples": a.samples,
               "chunks": len(parts), "chunks_generated_this_session": len(todo),
               "sampling": sampling, "thinking": thinking, "seconds": round(secs, 1), "tokens": ntok,
               "tokens_per_second": round(ntok / secs, 1) if secs else None, "gpu": torch.cuda.get_device_name(0),
               "vllm": vllm.__version__,
               "VLLM_USE_FLASHINFER_SAMPLER": os.environ["VLLM_USE_FLASHINFER_SAMPLER"]},
              open(out.replace(".jsonl", ".timing.json"), "w"), indent=1)
    print(f"{out}: {ntok:,} tokens in {secs:.0f} s" + (f" ({ntok / secs:,.0f} tok/s)" if secs else ""))


if __name__ == "__main__":
    main()
