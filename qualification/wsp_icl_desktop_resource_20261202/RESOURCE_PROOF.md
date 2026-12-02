# Fixed resource qualification for an existing 8 GiB CUDA device

The original scientific source remains immutable. Its 15,000,000,000-byte device admission fails on the observed RTX 4060, whose CUDA-visible capacity is 8,184,135,680 bytes. This document defines a new resource scope before any model is loaded, rather than treating the original scope as passed.

## Known tensor sizes and their limits

The original 494,032,768 unique parameters occupy exactly 1,976,131,072 bytes in float32. The tied embedding is counted once. One 896 by 4,864 down-projection contains 4,358,144 words, or 17,432,576 bytes. The two trained factors contain 5,760 words, or 23,040 bytes; factor gradients and Adam state are small, but the materialized outer product and matrix addition each create matrix-sized storage. A finite profile must include those materializations, downstream activations, loss tensors, allocator reservation and native workspaces rather than merely counting trainable parameters.

For a training batch of 16 and a predeclared maximum length 32, a full vocabulary-logit array has at most 16*32*151936*4 = 311,164,928 bytes. The actual training length comes only from the sixteen pinned training pairs. The qualification uses exactly the original training-batch function, initialization class and first learning rate. It performs two steps at each of all five declared layers, including a second backward after Adam state exists. It never chooses a layer, rate, checkpoint or quality result from these ten steps and restores the original full parameter and buffer inventory.

For resource-only generation, B=32 and L=512. A single eager attention score array is 32*14*512*512*4 = 469,762,048 bytes. Intermediate MLP arrays contain 32*512*4864*4 = 318,767,104 bytes each. A full 24-layer K/V cache at length 518 contains 2*24*32*518*2*64*4 = 407,371,776 bytes. Some intermediate arrays coexist; exact allocator reuse is backend dependent. These figures are component sizes, not an asserted total peak or universal bound.

The frozen Transformers 4.57.1 implementation makes generation materially smaller than teacher-forced all-position logits. Qwen2ForCausalLM.forward explicitly exposes logits_to_keep and slices hidden states before its output projection. GenerationMixin detects that explicit parameter and supplies logits_to_keep=1 by default. Consequently the greedy generation logit array is 32*1*151936*4 = 19,447,808 bytes rather than 32*512*151936*4. The exact installed Qwen and generation Python files must match the separately pinned complete official sources before construction; this is not inferred from a package version string alone.

The independent 1x512 teacher-loss stress does create full-position logits, again 311,164,928 bytes, and includes the original finite-output hook. Its input is generated only from training token IDs, not WikiText or test examples. The 512-token generation uses six forced minimum-length greedy steps to cover the maximum cache path of this request. The 518-token cache size above is a conservative component estimate; the final generated token need not itself enter another forward, so the actual final cache can contain 517 tokens. That qualification-only stopping constraint does not enter the scientific policy.

## Acceptance and inference boundary

Before construction, the new profile requires at least 6 GiB free CUDA memory and sets the PyTorch allocator fraction corresponding to 5,632 MiB. Both actual maximum allocated and maximum reserved memory must remain at or below that number. This API constrains PyTorch's allocator, not every CUDA driver or OS allocation and not other applications. The observed initial free memory, actual peaks and all requested and completed work are retained. Desktop graphics processes remain untouched.

There are 17 fixed model calls: 10 training forwards, six generation forwards and one no-gradient teacher-loss forward, with 10 backward and 10 Adam calls. The original forward hooks and independent outer counters must agree. Failure records preserve partial counts even if generation or a finite guard fails. There is no retry at a larger memory cap and no adjustment based on model quality.

A successful finite qualification supports proceeding under the same resource profile. It does not prove that every future input has the same peak. The separately frozen scientific variant will retain the original algorithm and add a pre-forward length admission guard, the same allocator cap and the same actual device identity. All original 15 configurations, 1,800 optimizer steps, development selection and published-suite metrics remain required for scientific completion. Qualification costs are added to, not hidden inside, the later comparison.

## Primary implementation sources

- https://github.com/huggingface/transformers/blob/v4.57.1/src/transformers/models/qwen2/modeling_qwen2.py
- https://github.com/huggingface/transformers/blob/v4.57.1/src/transformers/generation/utils.py
- https://huggingface.co/Qwen/Qwen2.5-0.5B/blob/060db6499f32faf8b98477b0a26969ef7d8b9987/config.json

The actual existing-device observations and original cloud failure receipts are retained separately. This protocol makes no assertion that a prior provider flag or COMPLETE state demonstrated a GPU.
