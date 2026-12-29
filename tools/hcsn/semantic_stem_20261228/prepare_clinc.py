"""Build Open-set Hepta routing inputs locally from a pinned official CLINC150 checkout.

Larson et al., EMNLP-IJCNLP 2019, https://aclanthology.org/D19-1131/
https://github.com/clinc/oos-eval/tree/828f8093932c8fe6ca7936c3d2e52903b1c523de
CC BY 3.0. We merge intent classes by official domain and mark other domains
as reject. The official OOS test split is also reject. Do not publish inputs.
"""
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys

COMMIT = "828f8093932c8fe6ca7936c3d2e52903b1c523de"
FILES = {"domains.json":"60a74358e52060e60b6128ae4efe679e9d6ba69c",
         "data_full.json":"7a7b26c5f2dfbbf213f3e67d2dd0727e1af545aa"}
ORDER = ["banking", "kitchen_and_dining", "auto_and_commute", "travel"]


def verify(condition, message):
    if not condition:
        raise ValueError(message)


def load(root, name):
    data = (root/name).read_bytes()
    git_blob = hashlib.sha1(f"blob {len(data)}\0".encode()+data).hexdigest()
    verify(git_blob == FILES[name], "source blob mismatch")
    return json.loads(data)


def save(path,obj):
    data = (json.dumps(obj, separators=(',',':'), ensure_ascii=False)+'\n').encode()
    with path.open('xb') as f:
        f.write(data)
    path.chmod(0o600)
    return hashlib.sha256(data).hexdigest()


def prepare(root,target):
    domains = load(root,'domains.json')
    label_to_domain = {k:d for d,intents in domains.items() for k in intents}
    verify(len(domains)==10 and len(label_to_domain)==150, "unexpected domain map")
    corpus = load(root,'data_full.json')
    inputs, gold, source, subset, original = [], [], [], [], []
    counts = Counter()
    for split in ('test','oos_test'):
        for row,(text,intent) in enumerate(corpus[split]):
            verify(isinstance(text,str) and text.strip(),"bad text")
            if split=='test':
                domain = label_to_domain[intent]
                answer = ORDER.index(domain)+1 if domain in ORDER else 0
                block = 'known' if answer else 'other'
                included = counts[intent]<5
            else:
                verify(intent=='oos',"unexpected OOS label")
                domain,answer,block = 'oos',0,'oos'
                included = row<150
            if included:
                subset.append(len(inputs))
            inputs.append(text)
            gold.append(answer)
            source.append(block)
            original.append([split,row,intent,domain])
            counts[intent]+=1
    verify(all(counts[k]==30 for k in label_to_domain) and counts['oos']==1000,"intent totals")
    verify(Counter(gold)=={0:3700,1:450,2:450,3:450,4:450},"primary totals")
    verify(Counter(gold[i] for i in subset)=={0:600,1:75,2:75,3:75,4:75},"subset totals")
    target.mkdir(mode=0o700,parents=True,exist_ok=False)
    hashes = {name:save(target/name,content) for name,content in {
        'requests.json':inputs, 'gold.json':gold, 'source.json':source,
        'intents.json':[v[2] for v in original],
        'subset.json':subset,'original_order.json':original,
        'subset_requests.json':[inputs[i]for i in subset]}.items()}
    metadata = {'source':'clinc/oos-eval','commit':COMMIT,'git_blobs':FILES,
                'license':'CC BY 3.0','official_test':len(corpus['test']),
                'official_oos_test':len(corpus['oos_test']),
                'distinct_exact_queries':len(set(inputs)),
                'outputs_sha256':hashes,'order':ORDER,
                'test_counts':dict(Counter(gold)),
                'dense_counts':dict(Counter(gold[i] for i in subset)),
                'prepare_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    save(target/'manifest.json',metadata)
    return metadata


if __name__ == '__main__':
    folder, output = map(Path,sys.argv[1:])
    print(json.dumps(prepare(folder,output),sort_keys=True,indent=2))
