"""A numerical address is never a typed receipt, grant, or executable command."""
from hashlib import sha256
import json
from pathlib import Path
import numpy as np
from tools.hcsn.leased_stem_20261230.model import HCSNConfig, FAMILIES, Stem
from tools.hcsn.leased_stem_20261230.owner import Owner

HERE = Path(__file__).resolve().parent
ENCODER = 'joint-source8-tag5-query7-v1'
CONTRACT = 'joint-signed-bits28-reset-pair-v1'
EXPECTED = '01cb118d42207b26d78ad0f09fcd2b5bbea8dad931f02835b4694bd670558ce4'
RECEIPT = 'e83a67a5ec847e38e0595704aff7414819d22361c7f9149effc23916045c0173'


def check(value):
    if not value:
        raise ValueError('invalid model, event type or numerical readout')


def sha(raw):
    return sha256(raw).hexdigest()


def convert(folder, receipt):
    """Map all F32 weights, adding six zero-valued feature columns to each head."""
    check(receipt.identity==RECEIPT and receipt.exact_receipt and receipt.backend=='hia-f64')
    meta = json.loads((HERE.parent/'confluence_growth/GROWN.json').read_bytes())
    raw = (Path(folder)/'manifest.json').read_bytes()
    check(sha(raw)==meta['manifest'])
    manifest = json.loads(raw)
    check(manifest['metadata']['target']==EXPECTED and manifest['metadata']['authority']=='DENY_ALL')
    check(tuple(manifest['metadata']['order'])==tuple(FAMILIES))
    config = HCSNConfig(**manifest['metadata']['config'])
    check(config.width==1024 and config.layers==24)
    table = {}
    for item in manifest['tensors']:
        piece, = item['chunks']
        path = Path(folder)/piece['file']
        check(sha(path.read_bytes())==piece['sha256'])
        a = np.load(path,allow_pickle=False,mmap_mode='r')
        check(a.dtype==np.dtype('<f4') and a.size==item['numel'])
        check(sha(a.tobytes())==item['payload_sha256'])
        table[item['name']] = a.reshape(item['shape'])
    check(len(table)==208 and sum(x.size for x in table.values())==100824092)
    head = np.zeros((28,config.width+7),dtype='<f4')
    for i,key in enumerate(FAMILIES):
        sl = slice(4*i,4*i+4)
        head[sl,:config.width] = table.pop('heads.'+key+'.weight')
        head[sl,-1] = table.pop('heads.'+key+'.bias')
    return Stem(config,table,head,receipt.rates,receipt.memory_weights,
                encoder=ENCODER,backend='hia-f64',contract=CONTRACT,exact_receipt=False)


def pair(bank,source,query):
    check(all(type(k) is int for k in (bank,source,query)))
    check(0<=bank<24 and 0<=source<8 and 0<=query<128)
    x = np.zeros(32)
    x[source] = 1.
    y = np.zeros(32)
    y[12:17] = 2*((bank>>np.arange(5))&1)-1
    y[20:27] = 2*((query>>np.arange(7))&1)-1
    return x,y


def proposed(values):
    z = np.asarray(values)
    check(z.shape==(28,) and z.dtype.kind=='f' and np.isfinite(z).all() and np.min(abs(z))>=.90)
    return dict(kind='numerical_candidate',bits=(z>0).astype('u1').tolist(),
                authority='DENY_ALL',external_actions=0)


class AddressCell:
    """Local ephemeral sessions. Exactly two events per numerical address."""
    def __init__(self,model,native):
        check(model.contract==CONTRACT and model.encoder==ENCODER and not model.exact_receipt)
        self._owner = Owner(':memory:',native=native)
        self._owner.register('address','numerical',model)
        self._model = model.identity
        self._serial = 0

    def read(self,bank,source,query):
        x,y = pair(bank,source,query)
        session = str(self._serial)
        self._serial += 1
        active = self._owner.begin('address',session)
        try:
            check(active['model']==self._model)
            self._owner.step(session,0,x,elapsed=0.)
            reply = self._owner.step(session,1,y,elapsed=0.)
            check(reply['model']==self._model and reply['sequence']==1)
            result = proposed(reply['values'])
            return dict(**result,model=self._model,epoch=reply['epoch'],address=[bank,source,query])
        finally:
            self._owner.finish(session)

    def close(self):
        self._owner.close()


class ReceiptCell:
    """Local synthetic outcome comparison. No address, proposal or raw score input."""
    def __init__(self,model,native):
        check(model.identity==RECEIPT and model.exact_receipt)
        self._owner = Owner(':memory:',native=native)
        self._owner.register('receipt','numeric-comparison',model)
        self._owner.begin('receipt','episode')

    def observe(self,sequence,event):
        allowed = ('no_observation','local_match','local_mismatch')
        check(type(event) is str and event in allowed)
        x = np.zeros(32)
        x[0] = (0.,1.,-1.)[allowed.index(event)]
        record = self._owner.step('episode',sequence,x,elapsed=1.)
        values = record['values'][20:24]
        label = ('retry','done','abstain')[int(np.argmax(values))]
        return dict(status='hypothesis',last_numeric_result=label,
                    observed_now=event!='no_observation',authority='DENY_ALL',external_actions=0)

    def close(self):
        self._owner.close()
