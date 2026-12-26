"""Small command-line entry points for the published data, source models and controls."""
import argparse
import json
from pathlib import Path
import tempfile

import numpy as np
import torch
from scipy.optimize import linear_sum_assignment
from torch.utils.data import DataLoader, TensorDataset
from torchvision.datasets import MNIST, FashionMNIST

import harness
import network
from confirmatory import baselines, prepare as training
from train_rotation_models import fixed_rotated
from train_small_models import MLP32, CNN8_16

ROOT = Path(__file__).resolve().parents[1]
DATA = {'MNIST': (MNIST, 'harness_private', 42), 'Fashion-MNIST': (FashionMNIST, 'fashion_panel/private', 1001)}
MODELS = {'mlp32': MLP32, 'large': network.build_model, 'cnn': CNN8_16}


def metadata(dataset):
    folder = ROOT / DATA[dataset][1]
    return folder, json.loads((folder/'manifest.json').read_text())


def dataset_object(dataset, train, download=False):
    cls = DATA[dataset][0]
    if download and cls is FashionMNIST:
        cls.mirrors = ['https://raw.githubusercontent.com/zalandoresearch/fashion-mnist/master/data/fashion/']
    return cls(ROOT/'data', train=train, download=download)


def prepare(dataset, download):
    folder, m = metadata(dataset)
    ds = dataset_object(dataset, True, download)
    dataset_object(dataset, False, download)
    for name, digest in m['dataset_sha256'].items():
        assert harness.digest(Path(ds.raw_folder)/name) == digest, name
    parts = [m[k] for k in ('train_indices','validation_indices','repair_indices')]
    assert sum(map(len,parts)) == len(set().union(*parts)) == len(ds)
    x,y = training.data_for(parts[2], ds)
    assert y.bincount().tolist() == [20]*10
    with tempfile.NamedTemporaryFile(dir=folder,suffix='.npz',delete=False) as out:
        path=Path(out.name)
        np.savez(out, inputs=x.numpy(), labels=y.numpy())
    try:
        if harness.digest(path) != m['repair_sha256']:
            raise ValueError('Repair data differ from the historical manifest')
        path.replace(folder/'repair.npz')
    finally:
        path.unlink(missing_ok=True)
    rotated, angles = fixed_rotated((x,y),60.,DATA[dataset][2]+100)
    np.savez(folder/'repair_rotation.npz',inputs=rotated[0].numpy(),labels=y.numpy(),angles=angles.numpy())
    print(dataset, [len(ids) for ids in parts], 'test', 10000)


class Evaluator(harness.Evaluator):
    def __init__(self, dataset, architecture, rotated=False):
        self.factory=MODELS[architecture]
        self.reference=self.factory().state_dict()
        _,m=metadata(dataset)
        test=dataset_object(dataset,False)
        for key,data,indices,offset in [('validation',dataset_object(dataset,True),m['validation_indices'],101),('test',test,range(len(test)),102)]:
            tensors=training.data_for(indices,data)
            if rotated:tensors,_=fixed_rotated(tensors,60.,DATA[dataset][2]+offset)
            setattr(self,key,DataLoader(TensorDataset(*tensors),batch_size=1024))


def evaluator(dataset,architecture,rotated=False):
    return Evaluator(dataset,architecture,rotated)


def assignment(state, images, labels, factory):
    model=factory().eval()
    model.load_state_dict(state)
    with torch.inference_mode():
        pred=model(images).argmax(1)
    confusion=torch.bincount(10*labels+pred,minlength=100).reshape(10,10)
    _,perm=linear_sum_assignment(confusion.numpy(),maximize=True)
    result=baselines.clone(state)
    for key in list(result)[-2:]:
        result[key]=state[key][perm]
    return result,perm.tolist()


def save_new(state,path):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('xb') as f:torch.save(state,f)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest='operation',required=True)
    for name in ['prepare','train','corrupt','repair','evaluate']:
        p=sub.add_parser(name)
        p.add_argument('--dataset',choices=DATA,default='MNIST')
        if name=='prepare':p.add_argument('--offline',action='store_true')
        if name=='train':
            p.add_argument('--seed',type=int,default=1001)
            p.add_argument('--target',type=int,choices=range(10),default=7)
            p.add_argument('--variant',choices=['BASE','US1','US10'],default='BASE')
            p.add_argument('--output-dir',type=Path,required=True)
        if name in ['corrupt','repair','evaluate']:
            p.add_argument('--checkpoint',type=Path,required=True)
            p.add_argument('--architecture',choices=MODELS,default='mlp32')
        if name in ['corrupt','repair']:p.add_argument('--output',type=Path,required=True)
        if name=='corrupt':
            p.add_argument('--fault',choices=['BIAS','SWAP'],required=True)
            p.add_argument('--target',type=int,choices=range(10),default=7)
        if name=='repair':p.add_argument('--method',choices=['bias-outlier','assignment','analytical'],required=True)
        if name=='evaluate':p.add_argument('--rotated',action='store_true')
    a=parser.parse_args();torch.set_num_threads(2)
    if a.operation=='prepare':return prepare(a.dataset,not a.offline)
    folder,m=metadata(a.dataset)
    if a.operation=='train':
        training.OUT=a.output_dir.resolve()
        ds=dataset_object(a.dataset,True); ids=m['train_indices']
        if a.variant!='BASE':
            own=[i for i in ids if int(ds.targets[i])==a.target]
            drop=set(own[round(len(own)*({'US1':.01,'US10':.1}[a.variant])):])
            ids=[i for i in ids if i not in drop]
        return training.train(a.seed,a.variant if a.variant=='BASE' else f'{a.variant}_{a.target}',training.data_for(ids,ds),training.data_for(m['validation_indices'],ds))
    e=evaluator(a.dataset,a.architecture,getattr(a,'rotated',False));state=e.load_state(a.checkpoint)
    if a.operation=='evaluate':
        print(json.dumps({split:e.metrics(state,split) for split in ('validation','test')},indent=2));return
    if a.operation=='corrupt':
        w,b=list(state)[-2:]
        if a.fault=='BIAS':state[b][a.target]-=3
        else:
            for k in (w,b):state[k][[7,9]]=state[k][[9,7]]
        return save_new(state,a.output)
    if a.method=='bias-outlier':
        if a.architecture=='large':raise ValueError('The published bias-outlier implementation uses classifier.bias')
        candidate,_=baselines.bias_outlier(state)
    else:
        with np.load(folder/'repair.npz') as data:x,y=torch.from_numpy(data['inputs']),torch.from_numpy(data['labels'])
        if a.method=='assignment':candidate,_=assignment(state,x,y,MODELS[a.architecture])
        else:
            if a.architecture!='mlp32':raise ValueError('The published analytical baseline uses MLP32')
            candidate,_=baselines.validation_choice(state,x,y,e)
    val=harness.feedback(e.metrics(candidate,'validation'),e.metrics(state,'validation'),.02)
    accepted=bool(e.diff(state,candidate) and val['balanced_accuracy_gain']>0 and val['retention_pass'])
    save_new(candidate if accepted else state,a.output)
    print(json.dumps(dict(validation_accepted=accepted,gain=val['balanced_accuracy_gain'],retention=val['retention_pass'])))
if __name__=='__main__':main()
