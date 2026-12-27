"""Optional replay wrapper for tokenizers whose vocabulary length is expensive to query."""
from pathlib import Path
import sys,json,zlib
from counter import HERE,UPSTREAM,END,EXIT,compute,sha,encode


class StaticVocabulary:
    def __init__(self,tokenizer):
        self.tokenizer=tokenizer
        self.n=len(tokenizer)

    def __len__(self):
        return self.n

    def __call__(self,*args,**kwargs):
        return self.tokenizer(*args,**kwargs)

    def __getattr__(self,key):
        return getattr(self.tokenizer,key)


def main(path):
    assert all(sha(Path(k).read_bytes())==h for k,h in UPSTREAM.items())
    sys.path.insert(0,str(Path.cwd()))
    import probe as up
    up.verify_assets()
    from transformers import AutoTokenizer
    original=AutoTokenizer.from_pretrained(str(up.ROOT),local_files_only=True,trust_remote_code=False,padding_side='left')
    tok=StaticVocabulary(original)
    assert (tok.pad_token_id,tok.eos_token_id)==END and tok.encode('</think>',add_special_tokens=False)==[EXIT]
    assert all(tok.encode(str(i),add_special_tokens=False)==[15+i] for i in range(10))
    doc=compute(up,tok)
    assert len(original)==len(tok)
    doc['scripts']['fast.py']=sha((HERE/'fast.py').read_bytes())
    raw=encode(doc)
    with path.open('xb') as f:
        f.write(zlib.compress(raw,9))
    print(json.dumps(dict(receipt=sha(raw),bytes=len(raw),checks=doc['natural_audits'],
          comparisons={p:doc['analysis'][p]['pairs']['base_both']['128']['cells']['correct'] for p in ('off','on')})))


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('enable assertions')
    main(Path(sys.argv[1]))
