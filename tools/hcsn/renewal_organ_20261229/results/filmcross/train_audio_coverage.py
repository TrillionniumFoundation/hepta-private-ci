"""Train-only source availability, using the previously cached ZIP
central directories. Never reads query text or downloads full archives."""
from pathlib import Path
import os,sys,json
HERE=Path(__file__).resolve().parent
if os.environ.get('METAPILOT_HOME'):sys.path.insert(0,os.environ['METAPILOT_HOME'])
import pilot_source as reader
from pilot_source import need,sha
CAT='6fd600685dd931382791b970ee4ac0f4b3182008461899b613d0542cdc5eaed2'
def inspect(path):
    raw=path.read_bytes();need(sha(raw)==CAT)
    meta=json.loads(raw)
    def deny(*args):raise ValueError('missing cached range')
    prior=reader.section;reader.section=deny;summary={}
    try:
        for h,n in enumerate(reader.TRAIN,1):
            item=meta[f'{h}-hop/audio/qa_train.npz']
            index=reader.central(item,'train',n,[])
            need(set(index)==set(range(n)))
            summary[str(h)]=dict(count=n,archive_bytes=item['size'],members_bytes=sum(v[2]for v in index.values()),
                mixed_split_mp3_bytes=meta[f'{h}-hop/audio/audio_mp3.tar.gz']['size'])
    finally:reader.section=prior
    return dict(program=sha(Path(__file__).read_bytes()),catalogue=CAT,train=summary,
                total_mfcc=sum(x['archive_bytes']for x in summary.values()),
                total_mixed_mp3=sum(x['mixed_split_mp3_bytes']for x in summary.values()),
                entity_mfcc=meta['entity/kb_entity.npz']['size'],entity_mp3=meta['entity/entity_mp3.tar.gz']['size'])
if __name__=='__main__':
    os.umask(0o077);need(len(sys.argv)==2)
    print(json.dumps(inspect(Path(sys.argv[1])),sort_keys=True,indent=2))
