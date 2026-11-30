import argparse,json,hashlib
from pathlib import Path
import numpy as np
p=argparse.ArgumentParser();p.add_argument('root',type=Path);root=p.parse_args().root
H=Path(__file__).resolve().parent
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def make(name,files):
    vec=[];own=[];cids=[];iids=[];texts=[];ledger=[]
    for path,start,ref in files:
        assert sha(path)==ref
        with np.load(path) as d:
            mask=d['owners']>=start;own.extend((d['owners'][mask]-start+len(iids)).tolist());vec.extend(d['images'][start:]);iids.extend(d['image_ids'][start:].tolist());texts.extend(d['captions'][mask]);cids.extend(d['caption_ids'][mask].tolist());ledger.append({'source':path.name,'sha':ref,'skip_images':start})
    assert iids==json.loads((H/'seal.json').read_text())['panels'][name]['ids']
    np.savez_compressed(H/(name+'_features.npz'),images=vec,image_ids=iids,captions=texts,caption_ids=cids)
    np.savez_compressed(H/(name+'_labels.npz'),owners=own)
    (H/(name+'_source.json')).write_text(json.dumps({'official_derived_sources':ledger,'input_sha':sha(H/(name+'_features.npz')),'labels_sha':sha(H/(name+'_labels.npz'))},indent=2)+'\n')
make('previous',[(root/'working/cohort.npz',2304,json.loads((root/'working/price-17/seal.json').read_text())['binding']['cohort_sha256']),(root/'working/external_512.npz',0,json.loads((root/'direct/external_source.json').read_text())['prepared_sha'])])
make('cache_disjoint',[(root/'wallonly/working/third_512.npz',0,json.loads((root/'wallonly/external_source.json').read_text())['prepared_sha'])])
