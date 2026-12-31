"""Independent default-search replay. Avoid slow weak-weight control on this path."""
from pathlib import Path
from tempfile import TemporaryDirectory
import sys,json
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from trial import load_page,branch,Full,clauses,natural,Listener

ORDER=(('status','flow_sum'),('days','release'),('status','compact'),
       ('status','flow'),('days','page'),('days','flow_sum'))


def compare(page,progress=False):
    scratch=HERE/'.scratch'
    scratch.mkdir(exist_ok=True,mode=0o700)
    result={}
    with TemporaryDirectory(dir=scratch) as tmp:
        narrow=Listener(tmp)
        for lane,key in ORDER:
            refs=clauses() if lane=='status' else natural()
            entry=branch(load_page(page),key,refs,Full(),None,
                         narrow if lane=='status' and key=='flow_sum' else None)
            result[lane+'_'+key]=entry
            if progress:
                print(json.dumps([lane,entry],sort_keys=True,separators=(',',':')),flush=True)
    return result


if __name__=='__main__':
    print(json.dumps(compare(Path(sys.argv[1])),sort_keys=True,indent=1))
