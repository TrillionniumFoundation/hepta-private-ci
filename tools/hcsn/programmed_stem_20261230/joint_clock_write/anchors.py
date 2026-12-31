"""Independent source and event identities, never taken from a candidate file."""
from hashlib import sha256
from pathlib import Path
import os
import sys
import json

D = Path(__file__).resolve().parent
E = D.parent
START,END,FIXED = 44336,50336,654*8
SOURCES = {
    "joint_patch/six.py": "db3eac339ff5d21f4d909715e24b37a5f2f551485762cee5f7f9c2f8a81f875f",
    "joint_patch/lang.py": "02700c16b17297ef782655ea2b421ec0459c83413626cf5c614049dc45cc9abc",
    "joint_patch/temporal.py": "546b832e317a2be65db0be729c1944f744152dfca9a36bc44fc6f00229395e9c",
    "joint_patch/vision.py": "c3154138473e7dcc977168f9be2a2d76d04ce1b2c5417d90f0b134862621846c",
    "joint_patch/replay34.py": "1da32b12811053ce277cbbf3d4bd67c16bc056f12b401d7207ab335753dd9e5c",
    "joint_patch/intervene.py": "81569411ac3501cca551d195cdaf1a80f7fd8c113c5fc38889c0ecb3ed0c892b",
    "joint_patch/mount.py": "587ac86856f3359d534515a86510ec61f82360cfac29e6c5707e1f632c8f61aa",
    "joint_patch/codec.py": "62c1686fd416b506a595fec8f4c0677bb9cc1291fbdb9ed28cfaa1111a7adbe6",
    "joint_distribution/run.py": "771dfa015d70db79770d11eaf129e2834356a3e7b24b7363cb3b2326aaebf7a8",
    "joint_portable/kernels.py": "439e035dc1b82a96d80a6e833854baa22aa55509627876487d5147c65783b540",
    "joint_clock_bridge/bridge.py": "d93f32f7568f5a4104768d703c74bf956c47ccb6768b2c1662066f6b771124ce",
    "joint_clock_bridge/evaluate.py": "e892d3967f727d583a28ca4cfbcd458ad98b3ef91f65190d3eca4ca6d2c7fea2",
    "joint_clock_bridge/RESULTS.json": "4b44b0309b4421fae91906d128278157b6422fdfcbf1e5085e3c84e7209abfa6"
}
PARENT_PAGE = '018d5b94b365ae728e9582def8473a66d1ff3da140821ab12efb05f9a60f85cf'
PARENT_WEIGHT = '00d5d8e1ee2f05f80266a9d6857ae7c41461e20a0635b515ba795c8bf7d12894'
PROGRAM = {
    'parent':'196a6a95bfc000c8a4b97036a5d5a296c3aca3d9a76fe67a18cf4245c67ed0af',
    'resident':'bcac5fbfe134d120af7f082abd0866ca18b13df650fdc74e23772e86d8e4648e',
    'learned':'9b0682ebe95100fea41368fd47caf970b3f2f86a8d9d4c3eaeebff190a789b89'}
POLICY = {
    'resident':'476e9676372da3611c385f199a91b1254206101ab6131b44e18afb758b7620c3',
    'learned':'269d25c9a0a9d1b6eb28461bc2c76ae1f64962490d0011e65f144b2d75b4d7ac'}


def check(condition,why):
    if not condition:
        raise ValueError(why)


def digest(x):
    return sha256(x).hexdigest()


def frozen(path,raw):
    if not path.exists():
        with path.open('xb') as f:
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())
    check(path.read_bytes()==raw,'different existing object: '+path.name)


def reject(fn,*args):
    try:
        fn(*args)
    except ValueError:
        return True
    raise AssertionError('unexpected acceptance')


def setup():
    check(__debug__,'assertions required')
    for name,stamp in SOURCES.items():
        check(digest((E/name).read_bytes())==stamp,'source '+name)
    work,dest = map(lambda p:Path(p).resolve(),sys.argv[1:3])
    check(dest.parent==D and dest.name.startswith('.') and dest.name not in ('.','..'),
          'outputs must be in a new hidden subdirectory of the experiment')
    dest.mkdir(exist_ok=True)
    if (work/'np').is_dir():
        sys.path.insert(0,str(work/'np'))
    os.environ['TMPDIR'] = str(dest)
    return work,dest

ALLOW = '77c5a97a4ce7b2008b98b2e8007ecff955c0a9728ff84e418a8e25595b577351'


def roster():
    raw = (D/'AUTH.json').read_bytes()
    check(digest(raw)==ALLOW,'authorization')
    data = json.loads(raw)
    for k,v in data['editions'].items():
        check(PROGRAM[k]==v['payload'],'edition')
    return data

def proposal(mode,events,origin):
    check(mode in POLICY and digest(events)==PROGRAM[mode] and digest(origin)==POLICY[mode],
          'no approval for the proposed source and target pair')
