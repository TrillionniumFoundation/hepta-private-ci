"""R25 replay of both groups, using the R23 numerical engine and original observations."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'cache'))
from replay import *
SCHEDULE=BASE/'schedule'
def main():
    X,Y=datasets()
    old=read(CACHE/'CPU.json')
    out=dict(input_sha=INPUT,arms=ARMS+['adaptive'],loss_tolerance=TOL,folds=[])
    pred=[]
    for shift,seeds in GROUPS.items():
        for seed in seeds:
            for ids in split(shift):
                row,part=trial(X,Y,seed,ids,shift)
                if shift==179:
                    prior=old['folds'][len(pred)]
                    assert row['center_sha']==prior['center_sha']
                    for arm in ARMS:
                        assert row['models'][arm]==prior['models'][arm]
                        assert row['choices'][arm]==prior['choices'][arm]
                pred.append(part)
                out['folds'].append(row)
    P=np.concatenate(pred,axis=0)
    assert P.shape==(10782,5)
    idx=np.vstack([np.concatenate(split(k)) for k in GROUPS]).astype('u2')
    persist(SCHEDULE,out,predictions=P,labels=Y.astype('u1'),indices=idx)
if __name__=='__main__':main()
