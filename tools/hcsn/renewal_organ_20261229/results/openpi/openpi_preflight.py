from pathlib import Path
import json,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from openpi_forward import checked,load,predict,ARMS
from openpi_grid import spans
from openpi_score import shape
from openpi_dev import train
def main(root):
    import itertools
    program=checked()
    bank=load()
    counts={}
    for topic,p in train(root):
        if counts.get(topic,0)>=5:continue
        test={k:p[k]for k in ['sentence_texts','participants']}
        y,c=predict(test,bank)
        for a in ARMS:
            shape(test,list(spans(test['sentence_texts']).values()),y[a],True)
        counts[topic]=counts.get(topic,0)+1
    if counts!={'food':5,'home':5,'hobbies':5}:raise ValueError('missing')
    print(json.dumps(dict(program=program,topics=counts,arms=ARMS),sort_keys=True))
if __name__=='__main__':main(Path(sys.argv[1]))
