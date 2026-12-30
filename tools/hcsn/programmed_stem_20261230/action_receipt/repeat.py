"""Compare two completed run files byte-for-byte. Do not merge partial runs."""
import json,hashlib,sys
from pathlib import Path


def inspect(path):
    b=Path(path).read_bytes()
    r=json.loads(b)
    if r['records']!=2784 or r['calc']['count']!=869 or not r['removed'] or not r['terminal']['integrity']:
        raise ValueError("incomplete batch")
    # A subset of UI traces is stored for inspection. The full sealed trace covers all mobile runs.
    examples=[(k,x['ui']['observed']) for k,x in r['examples'].items() if 'ui' in x]
    return b,dict(program=r['lock'][0],v8_table=r['native_table'],
        ui_example_hashes=hashlib.sha256(json.dumps(examples,separators=(',',':')).encode()).hexdigest(),
        ui_sample_count=len(examples),ods=r['calc']['ods'],csv=r['calc']['csv'],records=r['records'],
        journal=r['terminal']['log'],full_trace=r['trace'],result=hashlib.sha256(b).hexdigest())


if __name__=='__main__':
    left=Path(sys.argv[1])
    right=Path(sys.argv[2])
    if left.samefile(right):raise ValueError("use two distinct complete run files")
    a,x=inspect(left)
    b,y=inspect(right)
    if a!=b or x!=y:raise ValueError("inconsistent repeats")
    print(json.dumps(dict(consistent=True,runs=[x,y]),sort_keys=True,indent=2))
