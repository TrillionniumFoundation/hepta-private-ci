"""Prepare local JSON views from regular checked-out IOB2 files. Does not download data."""
import json,sys,re
from pathlib import Path
from hashlib import sha1
ROOT=Path(__file__).resolve().parent
def main(source,cache,kind):
    assert kind in ('words','tags')
    cache.mkdir(exist_ok=True)
    for lang,repo in json.loads((ROOT/'PINS.json').read_bytes()).items():
        for split,meta in repo['files'].items():
            if split=='train' and kind=='tags':continue
            raw=(source/meta['name']).read_bytes()
            assert len(raw)==meta['size'] and sha1(b'blob '+str(len(raw)).encode()+b'\x00'+raw).hexdigest()==meta['sha']
            data=[]
            for block in re.split(r'\n\s*\n+',raw.decode().strip()):
                data.append([s.split('\t')[1 if kind=='words' else 2] for s in block.split('\n') if re.match(r'^\d+\t',s)])
            filename=lang+'-'+split+('-tags' if kind=='tags' else '')+'.json'
            with (cache/filename).open('xb') as f:
                f.write(json.dumps(data,separators=(',',':'),ensure_ascii=False).encode())
if __name__=='__main__':main(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3])
