"""Authored literal table packer; no filter, seed or forward computation.

The content identity is not an authenticated owner or a prior model approval.
Preparation must run under a separately frozen environment/input protocol.
"""
from hashlib import sha256
import json
import math
import struct

PROFILE = 'gaussian33-pairwise-rne-r1'
SOURCE_SHA256 = '23044f6892a52839f698a848b07a6e490e63433667003d37b284b381a537c1f5'
RULES = {
    '961d9cce0831c2d17d35d167fc96a93769e598daf0059d1cb741a4aa4089a6d1': (1,1,'lower'),
    'b675c739c9b95aebdd95a0c9de1eb70aadb0e6a4d616154942ebcd5ca92ab5b1': (1,1,'upper'),
    'c700ae71af7494640e8e9f1d7c6169bdb28c53a1fcaab4f1d8aa4be62d749e37': (2,1,'upper'),
    'd5406372beef07c409e8a812022ea1a86576eb9bc33514f8dfc04e9856dc6b84': (1,3,'lower'),
    '93fe40f7b2a12b3fce59cb38a3216e91ac5bbfc38012cc9a07c920f3270ccfa9': (2,2,'lower'),
    'ef7e470140940fdf76528cfa003a4609c7712d7b6c3d84c87cd54c41928fd52c': (2,2,'upper'),
}
ALLOWED_PAIRS = {((1,1),(1,1)), ((2,1),(1,3)), ((2,2),(2,2))}


def _rule(raw, side):
    if type(raw) is not bytes:
        raise ValueError('complete immutable original rule bytes required')
    digest=sha256(raw).hexdigest()
    shape=RULES.get(digest)
    if shape is None or shape[2]!=side:
        raise ValueError('unknown original rule identity or axis')
    value=json.loads(raw)
    if value['config']['nodes']!=33 or value['float_weights_renormalized'] is not False:
        raise ValueError('exact 33 original unnormalised literals required')
    if (value['config']['alpha'],value['config']['beta'],value['config']['side'])!=shape:
        raise ValueError('original shape mismatch')
    xs=[];ws=[]
    for row in value['nodes']:
        x=float.fromhex(row['f64_node_hex']);w=float.fromhex(row['f64_weight_hex'])
        if not all(map(math.isfinite,(x,w))) or x.hex()!=row['f64_node_hex'] or w.hex()!=row['f64_weight_hex']:
            raise ValueError('noncanonical literal')
        if not 2.0**-20<=w<=1 or (xs and x<=xs[-1]):
            raise ValueError('literal weight/order domain')
        if not (0.5<x<=1-2.0**-11 if side=='upper' else 2.0**-11<=x<0.5):
            raise ValueError('fixed coefficient margin')
        xs.append(x);ws.append(w)
    if len(xs)!=33:raise ValueError('wrong array length')
    return digest,shape[:2],xs,ws


def pack_model(p_raw,h_raw):
    pd,ps,p,wp=_rule(p_raw,'upper');hd,hs,h,wh=_rule(h_raw,'lower')
    if (ps,hs) not in ALLOWED_PAIRS:raise ValueError('unqualified rule pair')
    arrays=(p,[1.0-x for x in p],h,[1.0-x for x in h],wp,wh)
    raw=bytearray(1712)
    raw[:8]=b'GPMODR00'
    struct.pack_into('<QQQ',raw,8,1,33,64)
    raw[64:96]=bytes.fromhex(pd);raw[96:128]=bytes.fromhex(hd)
    for base,values in zip((128,392,656,920,1184,1448),arrays):
        for i,value in enumerate(values):struct.pack_into('<d',raw,base+8*i,value)
    # No self-referential hash: model-id field is zero in the identity preimage.
    identity=sha256(b'hepta.gaussian-fixed-pairwise.model.r0\0'+PROFILE.encode()+b'\0'+
                    bytes.fromhex(SOURCE_SHA256)+bytes(raw)).digest()
    raw[32:64]=identity
    return bytes(raw),dict(model_id=identity.hex(),model_bytes_sha256=sha256(raw).hexdigest(),
                          p_rule_sha256=pd,h_rule_sha256=hd,profile=PROFILE,
                          core_source_sha256=SOURCE_SHA256,owner_authority=False)
