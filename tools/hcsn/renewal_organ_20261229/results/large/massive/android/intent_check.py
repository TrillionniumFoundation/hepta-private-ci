"""Offline receipt checks. Does not contact a device."""
from pathlib import Path
import hashlib,json,struct
import intent_driver as driver
def need(ok):
    if not ok:raise ValueError('receipt')
def sha(b):return hashlib.sha256(b).hexdigest()
def run():
    d=Path(__file__).resolve().parent
    rec=json.loads((d/'intent_device.json').read_bytes())
    p=rec['digests']
    need(p['sources']==driver.PINS)
    for name,h in driver.PINS.items():need(sha((d/name).read_bytes())==h)
    need(sha((d/'intent_driver.py').read_bytes())==p['driver'])
    expected=driver.expected_fields()
    def fingerprint(z):return sha((json.dumps(z,ensure_ascii=True,sort_keys=True)+'\n').encode())
    need(fingerprint(expected)==p['phases']and fingerprint(rec['steps'])==p['summary'])
    need(rec['steps']['success']and rec['steps']['cleanup']=='confirmed_absent')
    arm=json.loads((d.parent/'intent_native.json').read_bytes())['reports']
    streams=[arm[k]['matched']for k in ('prior','selected','all24')]
    need(rec['stream_hashes']==streams and rec['failed_attempt']['erroneous']==sha(bytes(240)))
    for k,v in expected.items():
        need(v['streams'].split('_')==streams and v['decisions']==rec['decisions'])
        prefix=b'INSTRUMENTATION_RESULT: '
        stdout=b''.join(prefix+(x+'='+y+'\n').encode()for x,y in v.items())
        end=b'INSTRUMENTATION_CODE: -1\n'
        need(driver.parse(stdout+end,v)==v)
        for test in (stdout,stdout+stdout+end,stdout+end+end,stdout.replace(v['decisions'].encode(),b'bad')+end):
            try:driver.parse(test,v)
            except ValueError:continue
            raise ValueError('accepted mutation')
    print('verified',len(expected),len(expected)*4)
if __name__=='__main__':run()
