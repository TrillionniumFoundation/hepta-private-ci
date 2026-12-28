"""On-host receipt audit. No media are copied or printed."""
from pathlib import Path
import hashlib
import json
import sys
from control import STAGES

HEAD_COST=(1,64,48,192)
FILES=('text.txt','audio.wav','image.png','video.apng')


def sha(x):
    return hashlib.sha256(x).hexdigest()


def file_hash(path):
    return sha(path.read_bytes())


def history(journal,sid):
    parent='-'
    for j,op in enumerate('BMLD'):
        req,resp=(journal/f'{sid}.{j}').read_text().split('\n')
        receipt,action=resp.split(' ',1)
        assert receipt==sha(f'hepta-v8-controller-1\n{req}\n{action}'.encode())
        assert req.startswith(f'{op} {sid} {parent} ')
        parent=receipt
        yield receipt,req,action


def check(folder):
    source=folder/'traces.json'
    if not source.exists():
        source=folder/'published.json'
    log=json.loads(source.read_text())
    count=0
    manifest=[]
    splits=('published',) if 'published' in log else ('evaluation','external','replica','live')
    for split in splits:
        live=split=='live'
        key='external' if live or split=='published' else split
        prev=folder/'live' if live else folder
        journal=folder/('live-journal' if live else 'journal')
        for group,g in enumerate(log[split]):
            base=prev/f'{key}-{group}'
            assert json.loads((prev/f'record-{key}-{group}.json').read_text())==g
            for j,row in enumerate(g['stages']):
                path=base/STAGES[j]
                if 'receipt' not in row:
                    assert live and not path.exists()
                    continue
                rec=path/'delivered.json'
                assert file_hash(rec)==row['receipt']
                data=json.loads(rec.read_text())
                assert data['model']==log['model'] and data['stage']==j
                assert len(set(data['ids']))==len(data['files'])==len(data['masks'])==16
                sid=data['group']
                assert sid==sha((base.name+log['model']+''.join(data['ids'])).encode())
                costs=[512*sum(c for k,c in enumerate(HEAD_COST) if v&(1<<k)) for v in data['masks']]
                assert costs==data['additional_macs'] and row['retained_macs']==sum(costs)
                assert data['files']==[[file_hash(path/str(i)/name) for name in FILES] for i in range(16)]
                if j==0:
                    assert data['parent']=='-' and not any(costs)
                else:
                    events=history(journal,sid)
                    p,_,command=next(events)
                    mid=set(map(int,command.split()[1:9]))
                    assert len(mid)==8 and {k for k,m in enumerate(data['masks']) if m&1}==mid
                    if j==2:
                        _,_,command=next(events)
                        assert set(map(int,command.split()[1:5]))<=mid
                        _,_,command=next(events)
                        assert list(map(int,command.split()[2:]))==data['masks']
                        p,req,action=next(events)
                        assert action==f'DONE {sum(costs)}'
                        assert req.split()[3:]==[s for i in range(16)
                            for s in [data['ids'][i],str(data['masks'][i]),str(costs[i]),*data['files'][i]]]
                    assert p==data['parent']
                count+=64
                manifest.append(row['receipt'])
    return dict(files=count,exits=len(manifest),root=sha(''.join(manifest).encode()),
                source_sha256=file_hash(source))


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('assertions required')
    print(json.dumps(check(Path(sys.argv[1]))))
