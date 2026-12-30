"""Compare effects across formats, not their distinct snapshot encodings."""
import json,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent
CAL=ROOT.parent/'calendar_eval'

def main():
    rows=json.loads((CAL/'LAB_RECEIPTS.json').read_bytes())
    if set(rows)!={'desktop','pocket4'}:
        raise ValueError('display receipts')
    for name in ('JVM_LAB','ANDROID_LAB'):
        p=ROOT/(name+'.json')
        subprocess.run([sys.executable,'-B',str(ROOT/'export.py'),'--verify',str(CAL/'LAB_INPUT.json'),str(p)],
                      check=True,capture_output=True)
        rows[name]=json.loads(p.read_bytes())
    if rows['JVM_LAB']!=rows['ANDROID_LAB']:
        raise ValueError('JVM and ART diverged')
    def projection(v):
        if (v['authority']!='DENY_ALL' or v['executed'] is not False or v['external_actions']!=0 or
            v['undo_count']!=6 or len(v['observations'])!=11):
            raise ValueError('status')
        return [(x['index'],x['outcome'],x['visible_ids']) for x in v['observations']]
    for r in rows.values():
        if projection(r)!=projection(rows['ANDROID_LAB']):
            raise ValueError('effect mismatch')
    print(json.dumps(dict(runtimes=4,unique_inputs=11,restores_each=6,matching_per_runtime=11,
          matching_java_records=True,external_actions=0),sort_keys=True))
if __name__=='__main__':
    main()
