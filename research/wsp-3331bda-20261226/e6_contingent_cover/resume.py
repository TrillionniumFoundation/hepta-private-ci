"""Mechanical import fix for confirm.py. Keep the frozen program unchanged."""
import confirm
from pool import MODEL,sys,digest,HERE,record

def main(mode):
    assert 'MODEL' not in vars(confirm)
    assert digest(HERE/'next_frozen.json')=='7532a856faa7c94631779c231e440d9b1c5b6f6949ebddfd93736d25919b31d9'
    assert digest(HERE/'confirm.py')=='8abf85ea0b7275ca3f9e5340796ae098d00c16512f168301eaf89fd05f7a5f50'
    files=('resume.py','ERRATA.md','next_frozen.json')
    fix={k:digest(HERE/k) for k in files}
    key=record('resume.json',fix,'run' if mode=='freeze' else 'verify')
    print('resume',key,flush=True)
    if mode!='freeze':
        confirm.MODEL=MODEL
        confirm.main(mode)

if __name__=='__main__':
    main(sys.argv[1])
