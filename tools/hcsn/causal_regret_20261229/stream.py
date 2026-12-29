"""Re-use two previously scored public panels. Paths and labels never enter predict()."""
import sys
from pathlib import Path
import numpy as np
HERE=Path(__file__).resolve().parent
CROSS=HERE.parent/'causal_crosshia_20261229'
sys.path.insert(0,str(CROSS))
from selection import ARMS,PREVIOUS,load,check,unpack,sources,save
from receiver import verify,train_data,support,Data,Field,Calibrator,Proposer,commit,sha,digest
from reserve import valid

EXPERTS=('dual','group','pole','full_online','prior_count','suffix','source_count','address_count',
         'temperature','calibrated','ratio_only','guarded')


def verify_data():
    verify()
    for line in (CROSS/'RESULTS.sha256').read_text().splitlines():
        h,p=line.split('  ',1)
        check(sha(CROSS/p)==h,'seal '+p)


def starting():
    _,initial=train_data()
    first=initial+[(r,x) for _,r,x in support()]
    return first+unpack(PREVIOUS/'data/features.npz',load(PREVIOUS/'data/events.json'))


class Bank:
    def __init__(self,field,records):
        self.data=Data(records)
        with np.load(PREVIOUS/'final.npz',allow_pickle=False) as z:
            self.edit=Calibrator(field,z['actual'],z['expected'])
            self.edit.W=z['weights']
        self.model=None
        self.pending=None

    def begin(self):
        valid(self.model is None,'already active')
        self.edit.begin()
        self.model=Proposer(self.data)
        self.rows=[]
        self.features=[]

    def predict(self,j,x):
        valid(self.model is not None and self.pending is None,'predict')
        g,p=self.model.predict(j,x)
        dual=p[3]
        low=self.model.model.pending[1]
        calibrated,_=self.edit.predict(j,g,dual,p[2])
        ix=(6*g+int(dual.argmax()))*32+j
        ratio=dual*np.sqrt((self.edit.count[0,ix]+.25)/(self.edit.expected[0,ix]+.25))
        self.pending=j,x
        return np.stack([dual,p[1],p[2],p[0],low[0],low[1],low[3],calibrated['count_mix'],
                         calibrated['temperature'],calibrated['edited'],ratio/ratio.sum(),calibrated['guarded']])

    def reveal(self,y):
        valid(self.pending is not None and type(y) is int and 0<=y<6,'reveal')
        j,x=self.pending
        self.model.reveal(y)
        self.edit.reveal(y)
        self.rows.append((0,j,y))
        self.features.append(x)
        self.pending=None

    def finish(self):
        valid(self.pending is None and self.model is not None and self.rows,'open')
        receipt=self.edit.finish()
        commit(self.data,self.rows,self.features)
        self.model=None
        return receipt
