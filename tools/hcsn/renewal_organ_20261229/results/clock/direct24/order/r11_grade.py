"""Replay the fixed short-stream panel under the alternative branch."""
from pathlib import Path
import json,sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from r11_test import grade
from r11_deploy import SELECT,PINS,sha,need
def main():
    rows=grade([SELECT])[0]
    need(all(t for z in rows.values()for k,t in z.items()if k.endswith('_ok')),'original screens')
    need(sha((json.dumps(rows,indent=1,sort_keys=True)+'\n').encode())==PINS['r11_grade.json'],'grade')
    return rows
if __name__=='__main__':print(json.dumps(main(),indent=1,sort_keys=True))
