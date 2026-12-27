"""Train-only preprocessing for observed Hepta event research exports."""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
import numpy as np
import torch
from weight_edit_train import HeadTarget

SCHEMA='hepta.hcsn.stem.observed-campaign.v1'
HEAD_WEIGHTS={'drive':.15,'prediction':1.,'value':1.}
HEAD_DIMS={'drive':4,'prediction':4,'value':1}

def file_sha256(path):
    digest=hashlib.sha256()
    with open(path,'rb') as stream:
        for block in iter(lambda:stream.read(8*1024*1024),b''): digest.update(block)
    return digest.hexdigest()

def json_digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()

class CampaignData:
    def __init__(self,path):
        self.path=Path(path).resolve();self.sha256=file_sha256(self.path)
        with np.load(self.path,allow_pickle=False) as source:
            required=('events_raw','next_observation_raw','next_observation_mask','value_usd','value_mask',
                      'train_indices','development_indices','test_indices')
            if any(key not in source for key in required): raise ValueError('missing observed-event fields')
            self.raw=np.asarray(source['events_raw'],dtype=np.float64)
            self.next_raw=np.asarray(source['next_observation_raw'],dtype=np.float64)
            self.value_raw=np.asarray(source['value_usd'],dtype=np.float64)
            self.next_mask=np.asarray(source['next_observation_mask'],dtype=bool)
            self.value_mask=np.asarray(source['value_mask'],dtype=bool)
            self.splits={}
            for split in ('train','development','test'):
                ids=source[split+'_indices']
                if ids.ndim!=1 or ids.dtype.kind not in 'iu': raise ValueError('split indices must be integers')
                self.splits[split]=np.asarray(ids,dtype=np.int64)
            n=len(self.raw)
            self.episode_ids=(np.asarray(source['episode_id']).astype(str).tolist() if 'episode_id' in source else [f'row:{i}' for i in range(n)])
            self.source_kinds=(np.asarray(source['source_kind']).astype(str).tolist() if 'source_kind' in source else ['observed_export']*n)
        if self.raw.ndim!=3 or self.raw.shape[1:]!=(24,8): raise ValueError('schema requires [N,24,8]')
        n,t,_=self.raw.shape
        if self.next_raw.shape!=(n,t,4) or self.value_raw.shape!=(n,t,1) or self.next_mask.shape!=(n,t) or self.value_mask.shape!=(n,t):
            raise ValueError('target/mask shape mismatch')
        if not np.isfinite(self.raw).all() or not np.isfinite(self.next_raw[self.next_mask]).all() or not np.isfinite(self.value_raw[self.value_mask]).all():
            raise ValueError('nonfinite active data')
        if self.next_mask[:,-1].any() or self.value_mask[:,:-1].any(): raise ValueError('target timing mismatch')
        if not np.array_equal(self.next_raw[:,:-1][self.next_mask[:,:-1]],self.raw[:,1:,:4][self.next_mask[:,:-1]]):
            raise ValueError('prediction labels differ from actual next observations')
        if np.any(self.raw[:,:-1,6:8]!=0): raise ValueError('future action leaked into earlier event')
        if not np.isin(self.raw[:,:,6],(-1.,0.,1.)).all() or not np.isin(self.raw[:,:,7],(0.,1.)).all():
            raise ValueError('side/known indicator mismatch')
        if len(self.episode_ids)!=n or len(set(self.episode_ids))!=n or len(self.source_kinds)!=n:
            raise ValueError('episode identities must be complete and unique')
        used=set()
        for name,ids in self.splits.items():
            current=set(ids.tolist())
            if not len(ids) or len(current)!=len(ids) or min(current)<0 or max(current)>=n or used.intersection(current):
                raise ValueError('splits must be nonempty, unique, disjoint and in range')
            used.update(current)
        train=self.splits['train'];samples=self.raw[train].reshape(-1,8)
        mean,std=samples.mean(0),np.maximum(samples.std(0),1e-6)
        mean[6:],std[6:]=0.,1.
        terminal=self.value_raw[train][self.value_mask[train]]
        value_mean=float(terminal.mean()) if terminal.size else 0.
        value_std=max(float(terminal.std()),1e-6) if terminal.size else 1.
        self.normalization=dict(schema=SCHEMA,dataset_sha256=self.sha256,fitted_partition='train',
            train_indices_sha256=json_digest(train.tolist()),feature_mean=mean.tolist(),feature_std=std.tolist(),
            unchanged_indicator_columns=[6,7],standard_deviation_floor=1e-6,value_mean_usd=value_mean,
            value_std_usd=value_std,training_value_components=int(terminal.size),input_clip_abs=8.,target_clipping=False,
            drive_semantics='current observed normalized four-feature reconstruction',
            prediction_semantics='next actually observed normalized four-feature prediction',
            value_semantics='observed selected-behavior terminal USD; no counterfactual/policy gradient')
        self.normalization_digest=json_digest(self.normalization)
        normalized=(self.raw-mean)/std
        self.inputs=np.clip(normalized,-8,8).astype(np.float32)
        self.targets={'drive':normalized[:,:,:4].astype(np.float32),
            'prediction':((self.next_raw-mean[:4])/std[:4]).astype(np.float32),
            'value':((self.value_raw-value_mean)/value_std).astype(np.float32)}
        self.masks={'drive':np.ones((n,t),bool),'prediction':self.next_mask,'value':self.value_mask}
        self.raw_targets={'drive':self.raw[:,:,:4],'prediction':self.next_raw,'value':self.value_raw}
        self.scales={'drive':std[:4],'prediction':std[:4],'value':np.asarray([value_std])}
        self.means={'drive':mean[:4],'prediction':mean[:4],'value':np.asarray([value_mean])}
        self.clipping={name:dict(input_components=int(np.count_nonzero(np.abs(normalized[ids])>8)),
            input_rows=int(np.any(np.abs(normalized[ids])>8,axis=-1).sum()),
            by_column=np.count_nonzero(np.abs(normalized[ids])>8,axis=(0,1)).tolist()) for name,ids in self.splits.items()}
        manifest=self.path.with_suffix('.manifest.json')
        self.source_manifest=json.loads(manifest.read_text()) if manifest.exists() else None
        self.source_manifest_sha256=file_sha256(manifest) if manifest.exists() else None
        if self.source_manifest and isinstance(self.source_manifest.get('artifact'),dict):
            claimed=self.source_manifest['artifact'].get('sha256')
            if claimed is not None and claimed!=self.sha256: raise ValueError('source manifest hash mismatch')

    def batch(self,ids,*,device='cpu',dtype=torch.float32):
        ids=np.asarray(ids,dtype=np.int64)
        x=torch.as_tensor(self.inputs[ids],device=device,dtype=dtype)
        targets={name:HeadTarget(torch.as_tensor(values[ids],device=device,dtype=torch.float32),kind='mse',
            mask=torch.as_tensor(self.masks[name][ids],device=device),weight=HEAD_WEIGHTS[name],scale=1.,
            provenance=f'{self.sha256}:{name}:{self.normalization_digest}')
            for name,values in self.targets.items() if self.masks[name][ids].any()}
        return x,targets

    def description(self):
        return dict(schema=SCHEMA,path=str(self.path),sha256=self.sha256,rows=len(self.raw),events=int(len(self.raw)*24),
            source_manifest_sha256=self.source_manifest_sha256,partitions={name:dict(episodes=len(ids),
            next_observation_rows=int(self.next_mask[ids].sum()),value_rows=int(self.value_mask[ids].sum()))
            for name,ids in self.splits.items()},normalization=self.normalization,normalization_digest=self.normalization_digest,
            clipping=self.clipping,historical_exposure='retrospective research exports; not a fresh blind test')

class DeterministicSampler:
    """Stateless seed/step sampling; optional terminal balancing uses masks only."""
    def __init__(self,data,seed,batch_size,terminal_fraction=None):
        if batch_size<1 or seed<0: raise ValueError('invalid batch/seed')
        if terminal_fraction is not None and not 0<=terminal_fraction<=1: raise ValueError('fraction must be in [0,1]')
        self.seed,self.batch_size,self.fraction=seed,batch_size,terminal_fraction
        train=data.splits['train'];terminal=data.value_mask[train].any(axis=1)
        self.pools={'all':train,'terminal':train[terminal],'observations':train[~terminal]}
        if terminal_fraction is not None and (not len(self.pools['terminal']) or not len(self.pools['observations'])):
            raise ValueError('terminal balancing needs both pools')
    def _take(self,pool,offset,count):
        values=self.pools[pool];result=[];salt={'all':0,'terminal':1,'observations':2}[pool]
        while count:
            epoch,position=divmod(offset,len(values))
            order=np.random.default_rng(np.random.SeedSequence([self.seed,salt,epoch])).permutation(values)
            size=min(count,len(values)-position);result.extend(order[position:position+size].tolist())
            offset+=size;count-=size
        return result
    def indices(self,step):
        if step<0: raise ValueError('step cannot be negative')
        b=self.batch_size
        if self.fraction is None: return self._take('all',step*b,b)
        before=int(np.floor(step*b*self.fraction));after=int(np.floor((step+1)*b*self.fraction))
        terminal=after-before
        return self._take('terminal',before,terminal)+self._take('observations',step*b-before,b-terminal)
