"""Compare normalized logits to the pinned Transformers Pythia on matched public inputs."""

from pathlib import Path
import sys
import json
import hashlib
import torch
from large_core import read_weights, run_layers, output, WEIGHTS, RELEASE


@torch.no_grad()
def test(folder, path):
    import transformers

    torch.set_num_threads(1)
    torch.manual_seed(3215)
    assert (
        hashlib.sha256((folder / "config.json").read_bytes()).hexdigest()
        == "76eb275107220e450d31258f792a2efcbee109d8b62ae0088260057dec06362f"
    )
    data = json.loads(path.read_text())
    ref = transformers.GPTNeoXForCausalLM.from_pretrained(
        folder, dtype=torch.float32, local_files_only=True, attn_implementation="eager"
    ).eval()
    raw = read_weights(folder / "model.safetensors", "cpu")
    checks = []
    for i in (0, 31, 63, 95):
        inputs = [data[i]["ids"][j] for j in (0, 1, 15, 17, 18, 21, 28, 40)]
        lengths = list(map(len, inputs))
        n = max(lengths)
        ids = torch.tensor([s + [0] * (n - len(s)) for s in inputs])
        last = torch.tensor(lengths) - 1
        mask = (torch.arange(n)[None, :] <= last[:, None]).long()
        capture = []

        def hook(layer, args):
            capture.append(args[0][torch.arange(len(inputs)), last])

        cb = ref.gpt_neox.layers[-1].mlp.register_forward_pre_hook(hook)
        signal = ref.gpt_neox(
            ids, attention_mask=mask, use_cache=False
        ).last_hidden_state
        cb.remove()
        actual = ref.embed_out(signal[torch.arange(len(inputs)), last])
        x, z = run_layers(raw, inputs)
        made = output(raw, z)
        error = float((actual - made).abs().max())
        diff = float((capture[0] - x).abs().max())
        if (
            error > 2e-4
            or diff > 2e-4
            or not torch.equal(made.argmax(-1), actual.argmax(-1))
        ):
            raise ArithmeticError(error, diff)
        checks.append(
            dict(
                case=data[i]["id"],
                num=len(inputs),
                logit=error,
                features=diff,
                top=made.argmax(-1).tolist(),
            )
        )
    return dict(
        transformers=str(transformers.__version__),
        torch=str(torch.__version__),
        model=WEIGHTS,
        revision=RELEASE,
        inputs=hashlib.sha256(path.read_bytes()).hexdigest(),
        tests=checks,
    )


if __name__ == "__main__":
    print(
        json.dumps(
            test(Path(sys.argv[1]), Path(sys.argv[2])), allow_nan=False, indent=1
        )
    )
