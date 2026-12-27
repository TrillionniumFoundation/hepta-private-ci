"""Whitelist train/development extraction; fixed temporal folds, no test targets."""
import datetime as dt
import json
from pathlib import Path
import zipfile
import numpy as np
from common import DATA_SHA,DEFINITION,SCHEMA,json_digest,normalize,sha_file,sources,write_json

def selected_rows(archive,name,ids):
 with archive.open(name+'.npy') as f:
  version=np.lib.format.read_magic(f)
  reader=np.lib.format.read_array_header_1_0 if version==(1,0) else np.lib.format.read_array_header_2_0
  shape,fortran,dtype=reader(f)
  if fortran or dtype.hasobject:raise ValueError('fixed C-order arrays required')
  ids=np.asarray(ids,np.int64)
  if len(np.unique(ids))!=len(ids) or np.any(ids<0) or np.any(ids>=shape[0]):raise ValueError('invalid whitelist row ids')
  width=int(np.prod(shape[1:]))*dtype.itemsize;begin=f.tell();out=np.empty((len(ids),)+shape[1:],dtype=dtype)
  order=np.argsort(ids);at=0
  while at<len(ids):
   end=at+1
   while end<len(ids) and ids[order[end]]==ids[order[end-1]]+1:end+=1
   f.seek(begin+int(ids[order[at]])*width);b=f.read((end-at)*width)
   if len(b)!=(end-at)*width:raise ValueError('truncated numeric array')
   out[order[at:end]]=np.frombuffer(b,dtype=dtype).reshape((end-at,)+shape[1:]);at=end
 return out

def fit_norm(raw):
 fixed=raw.copy();fixed[:,8]=np.log1p(raw[:,8]);fixed[:,9]=raw[:,9]/100.;fixed[:,10]=np.log1p(raw[:,10]/1048576.);fixed[:,11]=raw[:,11]/19.
 means=[];std=[];counts=[]
 for j in range(8,12):
  x=fixed[raw[:,j+4]==1,j];counts.append(len(x));means.append(float(x.mean()) if len(x) else 0.);std.append(max(float(x.std()),1e-6) if len(x) else 1.)
 return dict(schema='worker-causal-metadata-normalization.v1',resource_mean=means,resource_std=std,resource_present_count=counts,boolean_columns_unchanged=list(range(8))+list(range(12,16)),input_clip_abs=8.)

def prepare(args):
 root=Path(args.output);root.mkdir(parents=True,exist_ok=True)
 if (root/'plan.json').exists():raise FileExistsError('plan already frozen')
 if sha_file(args.dataset)!=DATA_SHA:raise ValueError('wrong worker dataset bytes')
 with np.load(args.dataset,allow_pickle=False) as a:
  train_ids=a['train_indices'].copy();dev_ids=a['development_indices'].copy();split=a['split_id'].copy()
 if set(train_ids.tolist())&set(dev_ids.tolist()) or np.any(split[train_ids]!=0) or np.any(split[dev_ids]!=1):raise ValueError('split index mismatch')
 all_train=np.flatnonzero(split==0);arrays={}
 with zipfile.ZipFile(args.dataset) as a:
  for name,ids in [('train',train_ids),('development',dev_ids)]:
   arrays[name]={key:selected_rows(a,key,ids) for key in ('features_raw','feature_mask','duration_ms','exit_nonzero','duration_mask','exit_nonzero_mask','request_group_id','start_unix_ms','end_unix_ms')}
  group_meta={key:selected_rows(a,key,all_train) for key in ('request_group_id','start_unix_ms','end_unix_ms')}
 for name,x in arrays.items():
  n=len(x['features_raw'])
  expected_feature_mask=np.ones((n,16),dtype=bool);expected_feature_mask[:,8:12]=x['features_raw'][:,12:16]==1
  if not np.array_equal(x['feature_mask'],expected_feature_mask):raise ValueError('resource mask differs from archived presence bits')
  if not n or not x['duration_mask'].all() or not x['exit_nonzero_mask'].all():raise ValueError('inactive label selected')
  if not np.isfinite(x['duration_ms']).all() or np.any(x['duration_ms']<0) or not np.isin(x['exit_nonzero'],[0,1]).all():raise ValueError('invalid labels')
  if np.any(x['end_unix_ms']<x['start_unix_ms']):raise ValueError('invalid elapsed order')
  if not np.array_equal(x['duration_ms'],x['end_unix_ms']-x['start_unix_ms']):raise ValueError('duration is not source interval')
 if set(arrays['train']['request_group_id'])&set(arrays['development']['request_group_id']):raise ValueError('request group leakage')
 groups={}
 for key,start,end in zip(group_meta['request_group_id'],group_meta['start_unix_ms'],group_meta['end_unix_ms']):
  value=groups.setdefault(bytes(key),[int(start),max(int(start),int(end))]);value[0]=min(value[0],int(start));value[1]=max(value[1],int(start),int(end))
 utc=lambda day:int(dt.datetime(2026,12,day,tzinfo=dt.timezone.utc).timestamp()*1000)
 cuts=[utc(day) for day in (4,7,10,13,16)];pending=[];fold_records=[]
 def add_view(name,fitdata,fitpos,evaldata,evalpos):
  norm=fit_norm(fitdata['features_raw'][fitpos]);record={'name':name,'normalization':norm,'normalization_digest':json_digest(norm)}
  for part,data,positions in [('fit',fitdata,fitpos),('validation',evaldata,evalpos)]:
   raw=data['features_raw'][positions];x,q,clip=normalize(raw,norm)
   entry=dict(view=name,partition=part,features=x,raw=raw,input_q24=q,log_duration=np.log1p(data['duration_ms'][positions]/1000.),duration_ms=data['duration_ms'][positions],exit_nonzero=data['exit_nonzero'][positions],group=data['request_group_id'][positions])
   pending.append(entry);record[part]=dict(rows=len(positions),groups=len(set(entry['group'])),clip=clip)
  return record
 train=arrays['train']
 for i in range(1,4):
  first=np.asarray([groups[bytes(g)][0] for g in train['request_group_id']]);last=np.asarray([groups[bytes(g)][1] for g in train['request_group_id']])
  fit=np.flatnonzero((first>=cuts[0])&(last<cuts[i]));val=np.flatnonzero((first>=cuts[i])&(last<cuts[i+1]))
  if min(len(fit),len(val))<2 or len(np.unique(train['exit_nonzero'][fit]))!=2:raise ValueError('fixed internal fold lacks usable rows/classes; do not relax silently')
  if set(train['request_group_id'][fit])&set(train['request_group_id'][val]):raise ValueError('internal group overlap')
  record=add_view('fold'+str(i),train,fit,train,val);record.update(fit_end_ms=cuts[i],validation_end_ms=cuts[i+1],source='train only; whole request groups purged at each fixed boundary');fold_records.append(record)
 final=add_view('final',train,np.arange(len(train_ids)),arrays['development'],np.arange(len(dev_ids)))
 finish_prepare(args,root,pending,fold_records,final,len(train_ids),len(dev_ids))

def finish_prepare(args,root,pending,folds,final,ntrain,ndev):
 all_q=np.concatenate([x['input_q24'] for x in pending]);unique,inverse=np.unique(all_q,axis=0,return_inverse=True)
 cache=root/'unique_encoder_inputs.npz';np.savez_compressed(cache,input_q24=unique)
 offset=0;views={}
 for x in pending:
  n=len(x['features']);name=x.pop('view');part=x.pop('partition');x.pop('input_q24');x['feature_index']=inverse[offset:offset+n];offset+=n
  output=root/'views'/f'{name}_{part}.npz';output.parent.mkdir(exist_ok=True);np.savez_compressed(output,**x)
  views.setdefault(name,{})[part]=dict(path=str(output.resolve()),sha256=sha_file(output),rows=n)
 plan=dict(schema=SCHEMA,sources=sources(),definition=DEFINITION,dataset_sha256=DATA_SHA,dataset_path=str(Path(args.dataset).resolve()),
  dataset_manifest_sha256=sha_file(Path(args.dataset).with_suffix('.manifest.json')),worker_test_targets_materialized=False,
  global_test_metric_used=False,train_rows=ntrain,development_rows=ndev,
  selection='prepare whitelist-stages train/development rows; parameter fitting and selection use training-only rolling folds; development metrics evaluated only after selection patch is frozen',
  folds=folds,final=final,views=views,unique_encoder_inputs=dict(path=str(cache.resolve()),sha256=sha_file(cache),rows=len(unique)),
  original_labeled_presentations_across_views=offset,duplicate_feature_evaluations_removed=offset-len(unique),
  sample_weights='one per physical execution; duplicate input compression uses exact multiplicities, not dropped labels',
  temporal_scope='retrospective conditional task; archived binary/label publication times not fully established; not prospective deployment validation')
 write_json(root/'plan.json',plan)
 print(json.dumps(dict(event='prepared',train=ntrain,development=ndev,unique_encoder_inputs=len(unique),folds=[dict(name=r['name'],fit=r['fit']['rows'],validation=r['validation']['rows']) for r in folds],worker_test_targets_materialized=False)),flush=True)

def load_view(plan,name,part):
 binding=plan['views'][name][part]
 if sha_file(binding['path'])!=binding['sha256']:raise ValueError('prepared rows changed')
 with np.load(binding['path'],allow_pickle=False) as a:return {key:a[key].copy() for key in a.files}
