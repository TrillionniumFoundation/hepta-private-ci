"""Create only the visible, author-order precomputation from exact question blobs."""
from pathlib import Path
from collections import Counter
from openpi_grid import *
def rows(root,split):
    raw,_,cnt=pages(root,split)
    excluded=pages(root,'train')[1]
    if split=='test':excluded|=pages(root,'dev')[1]
    out=[]
    for url,(_,steps) in raw.items():
        if url in excluded:continue
        out.append(dict(sentence_texts=steps,participants=list(spans(steps))))
    return out
def build(root,dest):
    assert not dest.exists();dest.mkdir(mode=0o700)
    summary={}
    for split in ['dev','test']:
        items=rows(root,split);part=dest/split;part.mkdir(mode=0o700)
        encoded=[dump(row)for row in items]
        assert len(encoded)==len(set(encoded))
        meta=write(part/'input.jsonl',b''.join(encoded))
        meta.update(pages=len(items),steps=sum(len(q['sentence_texts'])for q in items),slots=sum(len(q['participants'])for q in items),
                       order='first-author-occurrence',set_sha256=sha(b''.join(sorted(encoded))))
        assert (meta['pages'],meta['steps'],meta['slots'],meta['bytes'])==dict(dev=(22,109,2186,33890),test=(8,39,719,10966))[split]
        summary[split]=meta
    write(dest/'cache_identity.json',dump(summary));return summary
if __name__=='__main__':
    import sys
    os.umask(0o077)
    print(json.dumps(build(Path(sys.argv[1]),Path(sys.argv[2])),sort_keys=True))
