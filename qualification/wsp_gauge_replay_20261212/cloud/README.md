# Public Qwen 3.5 0.8B order-swap probes

Each file runs in a separate clean network-enabled T4 environment with recent Hugging Face Transformers, Safetensors, NumPy and PyTorch. They consume public Qwen and MATH-500 objects and the public p50c update only. Both scripts pin the model, patch, benchmark and the two BF16 matrices. The forward pass uses FP16. A local copy is restored after all mutations.

matched.py and matched_colab2.py use different fixed partitions of 311 integer-answer problems. The 32 optimization problems have both orders. Another 32 select by validation binary cross entropy. For the remaining 247 we measure both orders correct, mean binary log loss and an offset-cancelled score. Test partitions overlap. The foil differs in the last digit. This measures a forced-choice preference, not generative accuracy. The editor was previously evaluated on MATH-500. These are re-analyses of a familiar benchmark.

The two-matrix intervention changes 130,188 BF16 entries. Partial, reversed, shifted and half-amplitude controls use the same input data. The PGD baseline uses the exact 64-column masks in each matrix with a per-matrix norm cap set by the public patch. The step size is large and unstable in this pilot. The validation menu keeps the original for PGD on both splits. The study does not establish superiority over a properly tuned fine-tune.

Each successful run produces r15.json.gz with per-item margins and the data split. The published CSV summarizes fixed model choices and paired bootstrap intervals. analyze.py reads the two compressed results and their source and artifact digest receipts from the accompanying research bundle. No completions, problems, model weights, or task-specific device inputs are distributed here.
