"""Byte-only projection of a reviewed local-menu patch; never imports Torch."""
import argparse
import ast
import difflib
import hashlib
import json
from pathlib import Path

ORIGINAL_SHA256 = "3e1abbc12290bce9073dc1345d9557578cae90df898282a751d9b2ba4699a216"

REPLACEMENTS = (
    (
        "        block_num = (x == mask_token_id).sum() // block_size\n"
        "        if block_num * block_size < (x == mask_token_id).sum(): block_num += 1\n"
        "        input_length = input_ids.shape[-1]\n",
        "        input_length = input_ids.shape[-1]\n"
        "        if alg == 'origin':\n"
        "            block_num = (x == mask_token_id).sum() // block_size\n"
        "            if block_num * block_size < (x == mask_token_id).sum(): block_num += 1\n"
        "        else:\n"
        "            # Prefilled tokens do not shorten the physical generated span.\n"
        "            generated_width = x.shape[-1] - input_length\n"
        "            block_num = (generated_width + block_size - 1) // block_size\n",
    ),
    (
        "                if mask_index.sum() == 0: break\n",
        "                if mask_index.sum() == 0: break\n"
        "                if alg != 'origin' and not bool((mask_index & block_mask.unsqueeze(0)).any()):\n"
        "                    break  # An empty current block has no legal transfer.\n",
    ),
    (
        "                if i == 0:\n"
        "                    input_index = torch.where(mask_index[0]==True)[0][0]\n",
        "                if i == 0 and alg == 'origin':\n"
        "                    input_index = torch.where(mask_index[0]==True)[0][0]\n",
    ),
    (
        "                    block_mask_1 = block_mask[mask_index[0]]\n"
        "                    confidence = confidence + torch.where(block_mask_1, 0, -torch.inf).to(confidence.device)\n"
        "\n"
        "                    num_mask_token = mask_index.sum()\n"
        "                    num_mask_token = (x[:, block_mask] == mask_token_id).sum()\n"
        "                    number_transfer_tokens = int(num_mask_token * (1 - s / t)) if i < steps - 1 else num_mask_token\n"
        "                    number_transfer_tokens = max(number_transfer_tokens, 1)\n"
        "\n"
        "                    if number_transfer_tokens > 0:\n"
        "                        if alg_temp is None or alg_temp == 0:\n"
        "                            _, transfer_index = torch.topk(confidence, number_transfer_tokens)\n"
        "                        else:\n"
        "                            confidence = confidence / alg_temp\n"
        "                            confidence = F.softmax(confidence, dim=-1)\n"
        "                            transfer_index = torch.multinomial(confidence, num_samples=number_transfer_tokens)\n"
        "\n"
        "                        x0_ = torch.zeros_like(x0, device=self.device, dtype=torch.long) + mask_token_id\n"
        "                        x0_[transfer_index] = x0[transfer_index].clone()\n"
        "                        x[mask_index] = x0_\n",
        "                    positions = mask_index.nonzero(as_tuple=False)\n"
        "                    transfers = []\n"
        "                    for batch_index in range(x.shape[0]):\n"
        "                        legal = (positions[:, 0] == batch_index) & block_mask[positions[:, 1]]\n"
        "                        eligible = legal.nonzero(as_tuple=True)[0]\n"
        "                        num_mask_token = eligible.numel()\n"
        "                        if num_mask_token == 0:\n"
        "                            continue\n"
        "                        number_transfer_tokens = int(num_mask_token * (1 - s / t)) if i < steps - 1 else num_mask_token\n"
        "                        number_transfer_tokens = min(num_mask_token, max(number_transfer_tokens, 1))\n"
        "                        local_confidence = confidence[eligible]\n"
        "                        if not bool(torch.isfinite(local_confidence).all()):\n"
        "                            raise ValueError('Non-finite confidence in legal menu')\n"
        "                        if alg_temp is None or alg_temp == 0:\n"
        "                            _, chosen = torch.topk(local_confidence, number_transfer_tokens)\n"
        "                        else:\n"
        "                            probabilities = F.softmax(local_confidence / alg_temp, dim=-1)\n"
        "                            chosen = torch.multinomial(probabilities, num_samples=number_transfer_tokens)\n"
        "                        transfers.append(eligible[chosen])\n"
        "\n"
        "                    if transfers:\n"
        "                        # Finish every row's selection before publishing this step.\n"
        "                        selected = torch.cat(transfers)\n"
        "                        x[positions[selected, 0], positions[selected, 1]] = x0[selected].clone()\n",
    ),
)


def prepare(original):
    raw = original.read_bytes()
    if hashlib.sha256(raw).hexdigest() != ORIGINAL_SHA256:
        raise ValueError("Exact original sampler source required")
    text = raw.decode("utf-8")
    candidate = text
    for old, new in REPLACEMENTS:
        if candidate.count(old) != 1:
            raise ValueError("Each fixed source anchor must occur once")
        candidate = candidate.replace(old, new, 1)
    ast.parse(candidate)
    patch = "".join(difflib.unified_diff(text.splitlines(True), candidate.splitlines(True),
                   fromfile="original/generation_utils.py", tofile="candidate/generation_utils.py"))
    return candidate, patch


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument("--original", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    candidate, patch = prepare(args.original)
    args.output.mkdir(parents=False, exist_ok=False)
    for name, content in (("generation_utils.py", candidate), ("LOCALITY.patch", patch)):
        with (args.output / name).open("x", encoding="utf-8") as stream:
            stream.write(content)
    print(json.dumps({"candidate_sha256": hashlib.sha256(candidate.encode()).hexdigest(),
                      "source_projection_only": True, "scientific_execution": False}))


if __name__ == "__main__":
    main()
