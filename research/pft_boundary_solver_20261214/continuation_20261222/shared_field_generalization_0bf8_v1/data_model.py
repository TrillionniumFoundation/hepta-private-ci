"""Pinned public language data, article groups, frozen Pythia observations."""

import hashlib
import json
import re
import time
import urllib.request
from pathlib import Path

import numpy as np


def sha(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def fetch(url, path, maximum_bytes):
    path = Path(path)
    if not path.exists():
        temporary = path.with_suffix(path.suffix + '.partial')
        count = 0
        with urllib.request.urlopen(url, timeout=60) as source, temporary.open('wb') as out:
            for block in iter(lambda: source.read(65536), b''):
                count += len(block)
                if count > maximum_bytes:
                    raise RuntimeError('public source exceeds declared byte limit')
                out.write(block)
        temporary.replace(path)
    if path.stat().st_size > maximum_bytes:
        raise RuntimeError('cached public source exceeds byte limit')
    return {'bytes': path.stat().st_size, 'sha256': sha(path)}


def articles(path):
    import pyarrow.parquet as parquet
    rows = parquet.read_table(path, columns=['text'])['text'].to_pylist()
    groups, current = [], []
    for row in rows:
        if re.fullmatch(r'\s*= [^=\n].* =\s*', row):
            if current:
                groups.append(''.join(current))
            current = [row]
        elif current:
            current.append(row)
    if current:
        groups.append(''.join(current))
    return groups


def select_articles(texts, tokenizer, count, seed):
    selected = []
    for index in np.random.default_rng(seed).permutation(len(texts)):
        tokens = tokenizer.encode(texts[index]).ids
        if len(tokens) < 129:
            continue
        selected.append({'article_index': int(index),
                         'article_sha256': hashlib.sha256(texts[index].encode()).hexdigest(),
                         'tokens': tokens[:129]})
        if len(selected) == count:
            return selected
    raise RuntimeError('fewer eligible articles than frozen count')


class FrozenModel:
    def __init__(self, directory, protocol):
        import torch
        from tokenizers import Tokenizer
        from transformers import AutoModelForCausalLM
        self.torch = torch
        self.protocol = protocol
        root = Path(directory)
        root.mkdir(parents=True, exist_ok=True)
        self.identities = {}
        for name, expected in protocol['model']['files'].items():
            url = protocol['model']['base_url'] + '/' + name
            info = fetch(url, root / name, 80 * 1024 * 1024)
            if info['sha256'] != expected:
                raise RuntimeError('model identity mismatch: ' + name)
            self.identities[name] = info
        torch.set_num_threads(2)
        torch.set_num_interop_threads(1)
        self.model = AutoModelForCausalLM.from_pretrained(
            root, local_files_only=True, dtype=torch.float32,
            attn_implementation='eager').eval()
        self.model.requires_grad_(False)
        self.output_head = self.model.get_output_embeddings()
        if self.output_head is None or tuple(self.output_head.weight.shape) != (50304, 128):
            raise RuntimeError('unexpected public output-head shape')
        if getattr(self.output_head, 'bias', None) is not None:
            raise RuntimeError('unexpected bias in the frozen parent head')
        if self.output_head.weight is self.model.get_input_embeddings().weight:
            raise RuntimeError('unexpected tied parent output weights')
        self.tokenizer = Tokenizer.from_file(str(root / 'tokenizer.json'))
        self.before = self.state_digest()
        self.calls = 0
        self.input_tokens = 0
        self.observation_seconds = 0.0

    def state_digest(self):
        digest = hashlib.sha256()
        for name, value in sorted(self.model.state_dict().items()):
            array = value.detach().cpu().contiguous().numpy()
            digest.update(name.encode())
            digest.update(str(array.dtype).encode())
            digest.update(json.dumps(list(array.shape)).encode())
            digest.update(array.tobytes())
        return digest.hexdigest()

    def observe(self, selection, task_offset):
        torch = self.torch
        positions = self.protocol['target_positions']
        hidden, logits, labels, tasks, prefixes = [], [], [], [], []
        started = time.perf_counter()
        with torch.inference_mode():
            for start in range(0, len(selection), 4):
                batch = selection[start:start + 4]
                ids = torch.tensor([x['tokens'][:128] for x in batch], dtype=torch.long)
                h = self.model.gpt_neox(ids, attention_mask=torch.ones_like(ids),
                                        use_cache=False, return_dict=True).last_hidden_state
                h = h[:, positions, :].reshape(-1, h.shape[-1])
                z = self.output_head(h)
                hidden.append(h.cpu().numpy().copy())
                logits.append(z.cpu().numpy().copy())
                for index, item in enumerate(batch):
                    for position in positions:
                        labels.append(item['tokens'][position + 1])
                        tasks.append(task_offset + start + index)
                        prefixes.append(item['tokens'][:position + 1])
                self.calls += 1
                self.input_tokens += len(batch) * 128
        self.observation_seconds += time.perf_counter() - started
        return {'hidden': np.concatenate(hidden), 'z': np.concatenate(logits),
                'y': np.asarray(labels, dtype=np.int64),
                'task': np.asarray(tasks, dtype=np.int64), 'prefixes': prefixes}
