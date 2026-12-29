"""Independent metric check. Requires private prepared set and JSON integer predictions."""
import hashlib
import json
from pathlib import Path
import sys


def scores(root, predictions, dense=False):
    manifest = json.loads((root/"manifest.json").read_bytes())
    def material(name):
        data = (root/name).read_bytes()
        if hashlib.sha256(data).hexdigest()!=manifest['outputs_sha256'][name]:
            raise ValueError("input manifest differs")
        return json.loads(data)
    gold, source = material("gold.json"), material("source.json")
    rows = material('subset.json') if dense else list(range(len(gold)))
    if len(rows)!=len(predictions):
        raise ValueError('prediction count differs')
    matrix = [[0]*5 for _ in range(5)]
    support = {'known':0,'other':0,'oos':0}
    correct = dict.fromkeys(support,0)
    for idx,pred in zip(rows,predictions):
        if type(pred)is not int or pred not in range(5):
            raise ValueError('expected integer labels 0 to 4')
        truth = gold[idx]
        group = source[idx]
        support[group]+=1
        correct[group]+=int(truth==pred)
        matrix[truth][pred]+=1
    recall = [matrix[i][i]/sum(matrix[i]) for i in range(5)]
    return {'n':len(rows),'macro_recall':sum(recall)/5,
            'accuracy':sum(correct.values())/len(rows),
            'known_accuracy':correct['known']/support['known'],
            'near_rejection':correct['other']/support['other'],
            'oos_rejection':correct['oos']/support['oos'],
            'support':support,'recall':recall,'confusion':matrix}


if __name__ == '__main__':
    root,pred = map(Path,sys.argv[1:3])
    print(json.dumps(scores(root,json.loads(pred.read_bytes()),'--dense' in sys.argv[3:]),
                     ensure_ascii=False,indent=2))
