"""Real autoregressive continuation from prompt-induced recurrent initial states."""
import hashlib
import time

import torch


def state_digest(state):
    digest = hashlib.sha256()
    leaves = [state]
    shapes = []
    while leaves:
        value = leaves.pop(0)
        if isinstance(value, (list, tuple)):
            leaves[0:0] = value
        else:
            tensor = value.detach().cpu().contiguous()
            shapes.append(list(tensor.shape))
            digest.update(str(tuple(tensor.shape)).encode("ascii"))
            digest.update(tensor.numpy().tobytes())
    return dict(sha256=digest.hexdigest(), tensor_shapes=shapes)


@torch.no_grad()
def continuation(model, prompt, seed, new_bytes=192, temperature=0.8):
    prompt_bytes = prompt.encode("utf-8")
    if not prompt_bytes or new_bytes < 1 or temperature <= 0:
        raise ValueError("nonempty prompt and positive decoding configuration required")
    model.eval()
    tokens = torch.tensor([list(prompt_bytes)], dtype=torch.long)
    start = time.perf_counter()
    result = model(tokens)
    encode_seconds = time.perf_counter() - start
    initial_state = state_digest(result["state"])
    split = max(1, tokens.shape[1] // 2)
    if split < tokens.shape[1]:
        first = model(tokens[:, :split])
        second = model(tokens[:, split:], state=first["state"])
        streaming_error = float((second["logits"] - result["logits"][:, split:]).abs().max())
    else:
        streaming_error = 0.
    generator = torch.Generator(device="cpu").manual_seed(seed)
    sampled = []
    start = time.perf_counter()
    for index in range(new_bytes):
        probabilities = torch.softmax(result["logits"][:, -1] / temperature, dim=-1)
        token = torch.multinomial(probabilities, 1, generator=generator)
        sampled.append(int(token.item()))
        if index + 1 < new_bytes:
            result = model(token, state=result["state"])
    generation_seconds = time.perf_counter() - start
    raw = bytes(sampled)
    display = raw.decode("utf-8", errors="replace")
    return dict(prompt=prompt, prompt_sha256=hashlib.sha256(prompt_bytes).hexdigest(),
        prompt_bytes=len(prompt_bytes), initial_state=initial_state,
        generated_bytes=len(raw), generated_sha256=hashlib.sha256(raw).hexdigest(),
        generated_hex=raw.hex(), generated_text_utf8_replacement=display,
        utf8_replacement_characters=display.count("\ufffd"), unique_output_bytes=len(set(raw)),
        sample_seed=seed, temperature=temperature, encode_seconds=encode_seconds,
        generation_seconds=generation_seconds, output_bytes_per_second=len(raw) / generation_seconds,
        full_vs_chunked_prompt_max_abs_logit_error=streaming_error,
        recurrent_state_reused_for_every_generated_byte=True,
        no_template_or_echo_decoder=True)
