"""Cross-check the archive and offline run transcripts, without importing bundle code."""
from hashlib import sha256
from pathlib import Path
import argparse
import json
from zipfile import ZipFile

HERE=Path(__file__).resolve().parent
ASSETS='0724ad1cf54261d689717dfc5bb74b36728191da65a96753b4d45a6371a1c840'
PREFIX='hcsn_carry_0p1B/'


def require(v,name):
    if not v:
        raise ValueError(name)


def sha(data):
    return sha256(data).hexdigest()


def audit(folder,duplex,archive):
    def read(name):
        return json.loads((folder/name).read_bytes())
    ref=read('REFERENCE.json')
    tests=read('TESTS.json')
    assets=read('ASSETS.json')
    meta=read('PACKAGE.json')
    raw=json.loads((duplex/'MEMORY.json').read_bytes())
    require(sha((folder/'ASSETS.json').read_bytes())==ASSETS and len(assets)==22,'allowlist')
    require(ref['source']==raw['base'] and ref['hia']==raw['hia']['core_sha256'],'physical proof')
    physical=tests['physical']
    require(ref['transitions']==raw['transitions']==physical['trace'] and
            physical['operations']==raw['calls']==968,'updates')
    for p,r in zip(physical['stages'],raw['checks'],strict=True):
        require(p['revision']==r['revision'] and p['model']==r['model'] and
                p['q40']==r['integers'] and p['rows']==r['rows'],'state payload')
        receipt=ref['stages'][str(r['revision'])]
        require(all(receipt[k]==r[k] for k in ['model','integers','time','weight','rows']),'known state')
        if r['revision'] in (0,968):
            require(p['intent_identical'] and all(p['event_identical'].values()) and p['event_peak']==0,
                    'numeric replay')
    session=tests['sessions']
    require(len(session['negative'])==14 and session['abrupt_exit_recovered'] and
            session['isolated_restore']==session['backup']['revision']==3 and session['final_revision']==6,
            'session')
    if archive:
        require(sha(archive.read_bytes())==meta['zip_sha256'] and
                archive.stat().st_size==meta['zip_bytes'],'zip identity')
        data=set(assets)|{'carry.py','check.py','portable.py','START_ZH.md','REFERENCE.json','ASSETS.json'}
        with ZipFile(archive) as z:
            require(len(z.infolist())==meta['items']==29 and
                    set(z.namelist())=={PREFIX+x for x in data|{'SHA256SUMS'}} and
                    sum(r.file_size for r in z.infolist())==meta['payload_bytes'],'archive entries')
            sums=[]
            for name in sorted(data):
                blob=z.read(PREFIX+name)
                if name in assets:
                    require(sha(blob)==assets[name]['sha256'] and len(blob)==assets[name]['bytes'],name)
                else:
                    original=HERE if name.endswith('.py') else folder
                    require(blob==(original/name).read_bytes(),name)
                sums.append(sha(blob)+'  '+name+'\n')
            require(z.read(PREFIX+'SHA256SUMS')==''.join(sums).encode('ascii'),'member checksums')
    return dict(stages=len(physical['stages']),tensors_per_stage=208,updates=physical['operations'],
                failures_rejected=len(session['negative']),verified_zip=bool(archive),
                archive_sha256=meta['zip_sha256'])


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    for k in ('report','duplex'):
        parser.add_argument(k,type=Path)
    parser.add_argument('archive',nargs='?',type=Path)
    a=parser.parse_args()
    print(json.dumps(audit(a.report,a.duplex,a.archive),indent=2))
