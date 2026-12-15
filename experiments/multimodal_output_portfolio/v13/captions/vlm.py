"""Greedy single-request SmolVLM inference. Each view is a separate forward path."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import time

import numpy as np
from PIL import Image
import onnxruntime as ort
from tokenizers import Tokenizer

from decode import read_frames


def models(root):
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = opts.inter_op_num_threads = 1
    opts.enable_cpu_mem_arena = False

    def get(name):
        return ort.InferenceSession(str(root/'onnx'/(name+'.onnx')), opts,
                                    providers=['CPUExecutionProvider'])

    vision = get('vision_encoder_uint8')
    embed = get('embed_tokens_int8')
    decoder = get('decoder_model_merged_int8')
    tok = Tokenizer.from_file(str(root/'SmolVLM-256M-Instruct/tokenizer.json'))
    boundary = '<fake_token_around_image>'
    slots = boundary + '<global-img>' + '<image>'*64 + boundary
    template = ('<|im_start|>User:' + slots +
                'Write one short caption describing the main action.<end_of_utterance>\nAssistant:')
    prompt = np.array([tok.encode(template, add_special_tokens=False).ids], dtype='int64')
    assert (prompt == 49190).sum() == 64
    assert tok.token_to_id('<end_of_utterance>') == 49279
    ids = [x.name for x in decoder.get_inputs()][3:]
    assert all('past_key_values.' in v for v in ids)

    def infer(picture):
        image = np.asarray(picture, dtype=np.float32).transpose(2, 0, 1)/127.5 - 1
        vectors, = vision.run(None, dict(pixel_values=image[None,None],
                                        pixel_attention_mask=np.ones((1,1,512,512), bool)))
        assert vectors.shape == (1,64,576)
        x = prompt
        seen = 0
        kv = [np.empty((1,3,0,64), dtype=np.float32)] * len(ids)
        tokens, scores = [], []
        for _ in range(20):
            word, = embed.run(None, {'input_ids': x})
            if not seen:
                word[x==49190] = vectors[0]
            end = seen+x.shape[1]
            args = dict(inputs_embeds=word, attention_mask=np.ones((1,end),'int64'),
                        position_ids=np.arange(seen,end,dtype='int64')[None])
            args.update(zip(ids,kv,strict=True))
            logits, *kv = decoder.run(None,args)
            last = logits[0,-1]
            token = int(last.argmax())
            scores.append(float(-np.log(np.exp(last-last[token]).sum())))
            if token in (49279, 2):
                break
            tokens.append(token)
            x = np.array([[token]], dtype='int64')
            seen = end
        return [tok.decode(tokens, skip_special_tokens=True).strip(), round(float(np.mean(scores)),6),
                round(min(scores),6)]
    return infer


def views(frames):
    yield Image.fromarray(frames[3]).resize((512,512))
    mosaic = Image.new('RGB', (512,512))
    for i,j in enumerate((0,2,3,5)):
        mosaic.paste(Image.fromarray(frames[j]), (256*(i%2),256*(i//2)))
    yield mosaic


def run(root, limit):
    items=(root/'raw/manifest.jsonl').read_text().splitlines()[1:limit+1]
    path = root/'captions.jsonl'
    done = {json.loads(s)[1] for s in path.read_text().splitlines()} if path.exists() else set()
    infer = models(root)
    with path.open('a') as out:
        for i, line in enumerate(items):
            part, vid, digest = json.loads(line)
            if vid in done:
                continue
            start = time.perf_counter()
            src = root/'raw'/(vid+'.mp4')
            if sha256(src.read_bytes()).hexdigest()!=digest:
                raise ValueError(vid)
            frames=read_frames(src)
            row=[part,vid]
            for picture in views(frames):
                row.append(infer(picture))
            print(json.dumps(row), file=out, flush=True)
            print(i, round(time.perf_counter()-start,3),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('root',type=Path)
    p.add_argument('--limit',type=int,default=384)
    run(**vars(p.parse_args()))
