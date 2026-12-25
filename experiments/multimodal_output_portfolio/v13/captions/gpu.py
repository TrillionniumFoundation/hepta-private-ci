"""GPU independent replication with full 64 visual slots per view and a pinned text prompt."""
import base64
import concurrent.futures as futures
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import time
import zlib

MODEL = 'https://huggingface.co/HuggingFaceTB/SmolVLM-256M-Instruct/resolve/d039ab0d4b9311b617e8ffec1d06c8464364aeb3/'
DATA = 'https://huggingface.co/datasets/VLM2Vec/MSR-VTT/resolve/947b139d0c591235a3f311e45a31a88461bad0d2/raw_videos/'
WEIGHTS = {
    'config.json': 'b70fb4bfde88df9eeebc9d8ff523733b8bf70d6c9b06c610325960e06ae9db52',
    'generation_config.json': '067a2a54e5f87162ecac6e0e911cc4665fc8f7f3324794ecbac0f76badb56636',
    'model.safetensors': '74dea5904032e5ae99a2e0eef5179e6ac0f1dedc3ab0c7c2a5d4d387c843203e',
    'tokenizer.json': '5ece781dc8d2b2f3e2f289ca0ae50b17cfc27dd27bfe7971bb8241e0b964331a'
}


def grab(link, path, digest):
    if not path.exists():
        temp=path.with_suffix('.part')
        subprocess.run(['curl','-sSfL','--max-time','92','--retry','1',link,'-o',str(temp)],
                       check=True,stderr=subprocess.PIPE)
        temp.replace(path)
    if sha256(path.read_bytes()).hexdigest()!=digest:
        raise ValueError('content mismatch '+path.name)


def fetchpair(row):
    name=row[1]+'.mp4'
    p=Path('raw')/name
    grab(DATA+name,p,row[2])
    frames=read_frames(p)
    return np.stack([np.asarray(im) for im in views(frames)])


def gpu_run():
    import torch
    import transformers
    from tokenizers import Tokenizer
    import tokenizers
    start=time.monotonic()
    manifest=Path('manifest.jsonl').read_bytes()
    assert sha256(manifest).hexdigest()=='132149a2a46a87cefb956ea9699c06d8af9040eaea44205101b7bbe04976572f'
    items=[json.loads(x) for x in manifest.splitlines()[1:]]
    assert torch.cuda.is_available()
    result=dict(torch=str(torch.__version__),gpu=torch.cuda.get_device_name(),
                transformers=transformers.__version__,tokenizers=tokenizers.__version__,
                manifest=sha256(manifest).hexdigest(),rows=[],failed=[])
    Path('raw').mkdir(exist_ok=True)
    folder=Path('SmolVLM-256M-Instruct')
    folder.mkdir(exist_ok=True)
    pool=futures.ThreadPoolExecutor(8)
    downloads=[pool.submit(grab,MODEL+f,folder/f,h) for f,h in WEIGHTS.items()]
    frames=[pool.submit(fetchpair,r) for r in items]
    for f in downloads:
        f.result()
    model=transformers.Idefics3ForConditionalGeneration.from_pretrained(
        str(folder),torch_dtype=torch.float16,local_files_only=True,attn_implementation='sdpa').eval().cuda()
    tok=Tokenizer.from_file(str(folder/'tokenizer.json'))
    prompt=('<|im_start|>User:<fake_token_around_image><global-img>'+'<image>'*64+
            '<fake_token_around_image>Write one short caption describing the main action.<end_of_utterance>\nAssistant:')
    ids=torch.tensor([tok.encode(prompt,add_special_tokens=False).ids],device='cuda')
    assert (ids==49190).sum().item()==64
    result['model_ready_s']=time.monotonic()-start

    @torch.inference_mode()
    def decode(images):
        pixels=torch.as_tensor(np.concatenate(images),device='cuda').permute(0,3,1,2)
        pixels=(pixels.float()/127.5-1).half().unsqueeze(1)
        x=ids.repeat(len(pixels),1)
        gen=model.generate(input_ids=x, attention_mask=torch.ones_like(x),pixel_values=pixels,
                    do_sample=False,max_new_tokens=20,return_dict_in_generate=True,output_scores=True,
                    eos_token_id=49279,pad_token_id=2)
        seq=gen.sequences[:,x.shape[1]:]
        probs=torch.stack(gen.scores,dim=1).float().log_softmax(-1).gather(2,seq[:,:,None])[:,:,0]
        outputs=[]
        for tokens,lp in zip(seq.tolist(),probs.tolist()):
            n=tokens.index(49279)+1 if 49279 in tokens else len(tokens)
            outputs.append([tok.decode(tokens[:n],skip_special_tokens=True).strip(),
                           round(sum(lp[:n])/n,6),round(min(lp[:n]),6)])
        return outputs

    result['inference_s']=0.
    for k in range(0,len(items),8):
        batch=[]
        rows=[]
        for r,f in zip(items[k:k+8],frames[k:k+8]):
            try:
                batch.append(f.result(timeout=25))
                rows.append(r)
            except Exception as err:
                result['failed'].append([r[1],type(err).__name__])
        if batch:
            t=time.monotonic()
            outputs=decode(batch)
            result['inference_s']+=time.monotonic()-t
            result['rows'].extend([r[0],r[1],*outputs[2*i:2*i+2]] for i,r in enumerate(rows))
        if time.monotonic()-start>240:
            break
    pool.shutdown(wait=True,cancel_futures=True)
    result['wall_s']=time.monotonic()-start
    result['peak_mib']=torch.cuda.max_memory_allocated()/1048576
    return result


if __name__=='__main__':
    try:
        data=gpu_run()
    except Exception as exc:
        import traceback
        data=dict(error=type(exc).__name__,lines=[x.lineno for x in traceback.extract_tb(exc.__traceback__)],
                  detail=str(exc)[:140] if isinstance(exc,(ValueError,ImportError,TypeError,RuntimeError)) else '')
    Path('result.json').write_text(json.dumps(data,separators=(',',':')))
