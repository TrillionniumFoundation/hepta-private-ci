"""Produce counterfactual, costed descriptions with pretrained SmolVLM. No annotation reads."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import time

import numpy as np
from PIL import Image


def read_frames(path):
    """Decode six instants on a fixed normalized clock."""
    dur = float(subprocess.check_output(['ffprobe', '-v', 'error', '-of', 'csv=p=0',
                '-select_streams', 'v:0', '-show_entries', 'stream=duration', str(path)]))
    data = subprocess.check_output([
        'ffmpeg', '-loglevel', 'error', '-nostdin', '-threads', '1', '-filter_threads', '1',
        '-i', str(path), '-frames:v', '6', '-vf', f'fps={6/dur:.8f},scale=256:256',
        '-pix_fmt', 'rgb24', '-f', 'rawvideo', '-'])
    return np.frombuffer(data, dtype='u1').reshape(6, 256, 256, 3)


def pictures(frames):
    center = Image.fromarray(frames[3])
    grid = Image.new('RGB', (256, 256))
    for n, i in enumerate((0, 2, 3, 5)):
        grid.paste(Image.fromarray(frames[i]).resize((128, 128)), (128*(n%2), 128*(n//2)))
    return center, grid


def init(model_dir, size=256):
    import torch
    from transformers import AutoProcessor, AutoModelForImageTextToText
    p = AutoProcessor.from_pretrained(model_dir, use_fast=False, local_files_only=True)
    m = AutoModelForImageTextToText.from_pretrained(
        model_dir, torch_dtype=torch.bfloat16, local_files_only=True).eval()
    p.image_processor.do_image_splitting = False
    p.image_processor.max_image_size = p.image_processor.size = {'longest_edge': size}
    p.image_seq_len = m.model.image_seq_len = (size//64)**2
    question = 'What is happening? Give one very short caption.'
    q = p.apply_chat_template([dict(role='user', content=[dict(type='image'),
        dict(type='text', text=question)])], add_generation_prompt=True, tokenize=False)

    @torch.inference_mode()
    def decode(images):
        x = p(text=[q]*len(images), images=[[im] for im in images], return_tensors='pt', padding=True)
        gen = m.generate(**x, do_sample=False, max_new_tokens=14,
                         return_dict_in_generate=True, output_scores=True)
        tokens = gen.sequences[:, x.input_ids.shape[-1]:]
        probs = m.compute_transition_scores(gen.sequences, gen.scores, normalize_logits=True)
        out = []
        for text, row, lp in zip(p.batch_decode(tokens, skip_special_tokens=True), tokens, probs):
            used = lp[row != m.generation_config.pad_token_id]
            out.append([text.strip(), round(float(used.mean()), 6), round(float(used.min()), 6)])
        return out
    return decode


def main(root, size, batch, limit):
    manifest = (root / 'raw/manifest.jsonl').read_text().splitlines()[1:]
    path = root / f'pred{size}.jsonl'
    already = {json.loads(s)[1] for s in path.read_text().splitlines()} if path.exists() else set()
    rows = [json.loads(line) for line in manifest[:limit] if json.loads(line)[1] not in already]
    infer = init(root / 'SmolVLM-256M-Instruct', size)
    with path.open('a') as f:
        for k in range(0, len(rows), batch):
            views = []
            for part, vid, sha in rows[k:k+batch]:
                src = root / 'raw' / (vid + '.mp4')
                assert hashlib.sha256(src.read_bytes()).hexdigest() == sha
                views.extend(pictures(read_frames(src)))
            start = time.perf_counter()
            decoded = infer(views)
            print(k, len(views), round(time.perf_counter()-start, 3), flush=True)
            for i, (part, vid, _) in enumerate(rows[k:k+batch]):
                print(json.dumps([part, vid, *decoded[2*i:2*i+2]]), file=f, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('root', type=Path)
    parser.add_argument('--size', type=int, default=256)
    parser.add_argument('--batch', type=int, default=1)
    parser.add_argument('--limit', type=int, default=384)
    main(**vars(parser.parse_args()))
