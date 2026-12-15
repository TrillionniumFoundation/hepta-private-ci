"""Check the pinned dependencies in isolation. Only report statuses and dependency versions."""
import subprocess, pathlib, json, importlib.metadata as meta
from hashlib import sha256
base='https://huggingface.co/HuggingFaceTB/SmolVLM-256M-Instruct/resolve/d039ab0d4b9311b617e8ffec1d06c8464364aeb3/'
srcs=[base+'config.json',base+'model.safetensors',
      'https://huggingface.co/datasets/VLM2Vec/MSR-VTT/resolve/947b139d0c591235a3f311e45a31a88461bad0d2/raw_videos/video977.mp4',
      'https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-tiny.en.bin']
data={}
for pkg in ['torch','transformers','tokenizers','huggingface-hub','av','numpy']:
    try:data[pkg]=meta.version(pkg)
    except meta.PackageNotFoundError:data[pkg]=None
for url in srcs:
    name=url.rsplit('/',1)[1]
    args=['curl','-sfSL','--max-time','35','--range','0-1023','--max-filesize','2000000',
          '-o','dependency','-w','%{http_code}',url]
    p=subprocess.run(args,capture_output=True)
    data[name]=dict(code=p.returncode,http=p.stdout.decode()[:4])
    if p.returncode==0:
        b=pathlib.Path('dependency').read_bytes()
        data[name].update(size=len(b),digest=sha256(b[:1024]).hexdigest())
pathlib.Path('result.json').write_text(json.dumps(data))
