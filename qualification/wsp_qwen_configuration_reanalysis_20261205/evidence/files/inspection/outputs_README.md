# Per-answer outputs: preregistered outside check of the Qwen3.5-0.8B weight-space edit

Release v1, 2026-11-07. AI for Altruism (A4A). Contact: team@ai4altruism.org.
Preregistration: https://osf.io/w4g7u (DOI 10.17605/OSF.IO/W4G7U). Frozen code: wsp-check-prereg-v1.0.zip in https://osf.io/3r9vq.
Report: A4A technical report, "How Much of a Weight-Space Edit's Gain Does an Inference Configuration Recover?
A Preregistered Check on Qwen3.5-0.8B" (T. O. Cochran).

## Contents

outputs/   one gzipped JSON-lines file per condition, 2,000 answers each (500 MATH-500 problems x 4 samples), 10,000 in all
  think35__base.jsonl.gz       condition 1: unedited model, thinking on (temperature 0.6, top-p 0.95, top-k 20,
                               presence penalty 1.5, at most 32,768 tokens)
  think35__edited.jsonl.gz     condition 2: edited model, thinking on (same settings)
  nothink35__base.jsonl.gz     condition 3: unedited model, thinking off (temperature 0.7, top-p 0.8, top-k 20,
                               presence penalty 1.5, at most 8,192 tokens)
  nothink35__edited.jsonl.gz   condition 4: edited model, thinking off (same settings)
  think35t10__base.jsonl.gz    E1, exploratory: unedited model, thinking on at temperature 1.0, otherwise as condition 1
results/   analysis outputs: the registered analysis (frozen analyze.py, unmodified), the exploratory E1 analysis, and
           the post hoc analyses added after review
scripts/   the exploratory generation and analysis scripts, the post hoc analysis script, and the exploratory addendum
           as declared on 2026-11-07; the registered code is in the frozen zip on OSF
SHA256SUMS hashes of every file here, and of each output file uncompressed

## Fields (one JSON object per line)

id             MATH-500 problem id (HuggingFaceH4/MATH-500 at revision 6e4ed1a2a79af7d8630a6b768ec859cb5af4d3be)
sample         0-3, the sample number for that problem
answer         the MATH-500 reference answer
text           the model's full generated text
n_tokens       generated tokens
finish_reason  "stop" if the answer finished, "length" if it reached the token limit
prefix_chars   character length of the text at 4,096 / 8,192 / 16,384 tokens, where the answer is longer, for the
               retrospective prefix analysis

## How they were made

Models: Qwen/Qwen3.5-0.8B at revision 2fc06364715b967f1860aea9cf38778875588b17 (unedited) and
RikiyaT/Qwen3.5-0.8B-weight-space-programming at d1671a178705bcab7644806d23c535517f35723b (edited). The prompt is the
problem followed by "Please reason step by step, and put your final answer within \boxed{}." in the model's chat
template. Generation: vLLM 0.33.0, bfloat16, one NVIDIA A40, sampling seed 0, vLLM's own top-k/top-p sampler.
Grading: the original authors' grader (last \boxed{} answer, compared with Math-Verify), unchanged.
Registered run 2026-11-06/07; E1 2026-11-07. vLLM sampling is not bitwise deterministic.

## License

A4A's contribution is released under CC0 1.0. The generated text is output of Qwen3.5-0.8B (Apache-2.0). The
reference answers come from MATH-500 and remain under that dataset's terms.
