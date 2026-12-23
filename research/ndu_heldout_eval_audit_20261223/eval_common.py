"""Frozen explicit fixed-pair identities; exact arithmetic and no model imports."""
from fractions import Fraction as F
import math

from audit_bundle import canonical, descriptor, digest, need, parse, sha
from audit_codec import pair, rational

LABELS=('initial','head8')
CONTEXTS=tuple(range(8))
METRICS=('G','fee','reward','depth','completion','failure','text_invalid','text_empty','text_bytes')
FEES=(F(10,64),F(15,64),F(19,64))
MODE='fixed-checkpoint-eval'
INITIAL=dict(bytes=3308588,sha256='a20597953b27e4a501612dcc1d159ef64d82b5b0d37b9b352a14ff3d73bc134d')
HEAD8=dict(bytes=3308588,sha256='90fab334794c9dbfae2b1eaf8d64fd97497cd14ca6c615a53686ac18d24b6654')
CHECKPOINTS=dict(initial=INITIAL,head8=HEAD8)
LAYOUTS={
 'initial':dict(bytes=5415,sha256='eecac610ba76e3a4cc78f2f3b418c3cd126aeb2c310d1c387681488764aa9a53'),
 'head8':dict(bytes=5415,sha256='4fc62b34f96f6ebe23bb8e516ec91fd0d2e81177e056a0c987ed1a3e63a3e3d0')}
ORIGINAL_TRAIN_ARCHIVE=dict(bytes=47396463,sha256='e59ad0d05752501e9519f7cc1b23d8dc2a38e290ae55384a6bc1372bca22100f')
BANK_INPUT=dict(name='natural-bank.zip',bytes=2803293,sha256='173987dba2cc71f5bde849dc07b06d7b3b6d14143f4cb4737c02d4672d6d63e5')
INPUT_NAMES=('checkpoint-reconstruction.json','head8-head0-span.f32le','head8.layout.json',
             'initial.f32le','initial.layout.json','natural-bank.zip')
OFFSET,LENGTH,END=57548,1118464,1176012
SOURCE_SHA='8560d4259860911970862e7c71d3d2feb3fcafa49b1e290ad9d9f45e81a55bf7'
PROTOCOL_SHA='e2f97a3828790577a0582b01dd86794a4ffcadc3ad99e41c5ec70c4ff1ffd75f'
CORE_SHA='2e738f3ed27cb6dc3b4cf260b426dc8675ff5bf46fd65b3f562581d97d85f937'
SNAPSHOT_SHA='cae065951c9e915448a5077bee0fd6491c6d45ccbf73d6da6e1ddb9327d55a64'
ENV_SHA='363983cdb8f71767404cfc86a5d59cfaf5dbe9c68dd19ee2c5e0dd01df7b7821'
PROFILE='private-ml-cpu600-as16g-art96m-v1'
CONTRACT_SHA='5262a4deef15c0351b85daf87ff8afea07fc8582ce7f865f4adcae45cf7bf625'
CALLS=dict(initial=8,head=608,policy=72,advance=64,phase_rows=8)


def identity(raw):
    return dict(bytes=len(raw),sha256=sha(raw))


def exact_int(value,expected,message):
    need(type(value) is int and value==expected,message)


def finite_nonnegative(value,message):
    need(type(value) in (int,float) and math.isfinite(value) and value>=0,message)
    return value


def retained(bundle,row):
    descriptor(row)
    need(bundle.files.get(row['name'])==row,'Every retained descriptor matches original ZIP')
    return bundle.read(row['name'])


def read_json(bundle,name,cap=262144):
    return parse(bundle.read(name,cap))


def pack(value):
    if isinstance(value,F):
        return pair(value)
    if type(value) is dict:
        return {k:pack(v) for k,v in value.items()}
    if type(value) in (tuple,list):
        return [pack(v) for v in value]
    return value
