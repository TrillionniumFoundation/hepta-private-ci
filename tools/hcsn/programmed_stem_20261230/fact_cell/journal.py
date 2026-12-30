"""Apply local, explicit weight rows without importing the authoring fixture."""
import sys,json
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from cell import Cell,need,sha


def replay(directory,version):
    directory=Path(directory)
    index=json.loads((directory/'EDITS.json').read_bytes())
    need(type(version) is int and 0<=version<=len(index['edits']),'version')
    model=Cell.load(directory/'WEIGHTS.json').split()
    need(index['parent']==model.index_version,'parent')
    for patch in index['edits'][:version]:
        r,i,target=patch['relation'],patch['source'],patch['target']
        receipt=model.receipt(r,i)
        need(patch['before_revision']==receipt[2] and
             patch['before_digest']==sha(receipt[3]),'parent row')
        model=model.edit(patch['operation'],r,i,tuple(patch['old_support']),target,receipt)
        need(model.canonical()[r,i].tolist()==patch['new_row'] and
             sha(model.canonical().tobytes())==patch['tensor'],'patch')
    return model


if __name__=='__main__':
    if len(sys.argv)!=4:
        raise SystemExit('journal.py ARTIFACT_DIRECTORY VERSION QUESTION')
    x=replay(sys.argv[1],int(sys.argv[2]))
    print(json.dumps(x.ask(sys.argv[3]),ensure_ascii=False))
