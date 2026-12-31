"""Run the selected arm on the second untouched combination set, then audit controls."""
from pathlib import Path
import sys,json
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from art_select import a2
from art_control import test
from art_choice import WIN
from art_diag import sha,check
def main(base,folder):
    record=json.loads((folder/'art_selected.json').read_bytes())
    check(record['best']==WIN,'locked choice')
    fresh=a2(base,folder)
    result=dict(best=WIN,confirmed=fresh,controls=test())
    data=(json.dumps(result,sort_keys=True,allow_nan=False,indent=1)+'\n').encode()
    with (folder/'art_results.json').open('xb')as s:s.write(data)
    return sha(data)
if __name__=='__main__':print(main(Path(sys.argv[1]),Path(sys.argv[2])))
