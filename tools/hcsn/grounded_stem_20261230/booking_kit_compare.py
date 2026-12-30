"""Recompute the approved comparison sets serially and require byte-for-byte matching transcripts."""
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE=Path(__file__).resolve().parent
BASE=HERE if (HERE/'booking_desk.sha256').exists() else HERE.parent/'booking_desk_lab'
PINS={
 'synthetic':('f90c1adbdf33aa50cfcb729d5c2d355cb098155c94ea2f95fbfc88d633c9a64d',
              'd93ad614f8d52166c87463a8c78214a2288666a2b9114a81b8bf0f011affb5ed',
              'd17d2286c7da941ae96644eb7c4c309b87413eef5b941d115a90f664079b10b2',
              'a375fd4850bf9e3eefd80153f9feb77f15581e8dec532d70d89d7b9756b46818'),
 'next':('cecfcd8ecac91fc78462361f7433a55e61cb24ab8ce1daba13862e9357c5222a',
         '2e318495df8e0f14f7d70d3421f08442ce70545bd9bdb1d8fd1fdde55ae1b996',
         '46365419102bd36ef133bde052fb6070f2033f64e6b11e954800adb909d62119',
         'b90d957320ba784f5b46bbf6b4121090d22659b08d8d334ecc4e0c36e2a8764b')}


def require(ok,why):
    if not ok:
        raise ValueError(why)


def compare(label,paths):
    data=[p.read_bytes() for p in paths]
    pins=PINS[label]
    require(tuple(sha256(b).hexdigest() for b in data)==pins,'unexpected comparison inputs')
    permits,proposals=paths[:2]
    with TemporaryDirectory(prefix='compare-kit-') as d:
        env=dict(HOME=d,TMPDIR=d,PATH='/usr/bin:/bin',LANG='C.UTF-8')
        r=subprocess.run([sys.executable,'-B',str(HERE/'booking_kit.py'),permits,pins[0],proposals,pins[1]],
                         cwd=d,env=env,capture_output=True,timeout=360)
        require(r.returncode==0,'Kit run failed '+repr(r.stderr[-260:]))
        out=Path(d)/'trace.json'
        out.write_bytes(r.stdout)
        checks=subprocess.run([sys.executable,'-B',str(BASE/'booking_desk_verify.py'),permits,proposals,out],
                              cwd=d,env=env,capture_output=True,check=True,timeout=30).stdout
    require(r.stdout==data[2]==(HERE/f'booking_kit_{label}.json').read_bytes(),'different trace')
    require(checks==data[3]==(HERE/f'booking_kit_{label}.check.json').read_bytes(),'different checks')
    stats=json.loads(r.stderr)
    actual=json.loads(checks)
    require(len(stats['children'])==actual['calc_launches']==3,'expected three Calc workers')
    return dict(input=label,cases=actual['cases'],saved=len(actual['saved']),trace=pins[2],checks=pins[3],
                identical=True,rss=stats)


def main():
    os.umask(0o077)
    if len(sys.argv)>2:
        raise SystemExit('booking_kit_compare.py [DIRECTORY_WITH_BOOKING_NEXT_INPUTS]')
    data=[compare('synthetic',[BASE/('booking_desk_'+name) for name in
             ('permits.jsonl','proposals.jsonl','results.json','checks.json')])]
    if len(sys.argv)==2:
        folder=Path(sys.argv[1]).resolve()
        data.append(compare('next',[folder/('booking_next_'+name) for name in
                 ('tickets.jsonl','memory.jsonl','desk.json','desk_check.json')]))
    print(json.dumps(data,sort_keys=True,separators=(',',':')))


if __name__=='__main__':
    main()
