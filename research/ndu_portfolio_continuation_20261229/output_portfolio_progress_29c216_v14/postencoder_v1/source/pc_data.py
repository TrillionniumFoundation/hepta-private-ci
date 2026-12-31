"""Producer-side fixed existing assets and disjoint new-training slices."""
import struct
import pc_contract as C
import pc_io as I

def load(source,writer):
 full={};tokens={}
 for kind,d in C.ARCHIVES.items():
  raw,m=I.read(d['path'],8<<20,{k:d[k] for k in ('bytes','sha256')})
  writer.put('assets/'+kind+'.zip',raw);tokens[kind]=m
  full[kind]=I.zip_members(raw,I.parse((source/'inputs'/(kind.upper()+'_MEMBERS.json')).read_bytes()))
 spec=I.parse((source/'INPUT_CONTRACT.json').read_bytes());subset=full['private']['data/fashion_subset.zip']
 I.require(I.exact(I.pin(subset),{k:spec['dataset_archive'][k] for k in ('bytes','sha256')}),'Exact original dataset')
 data=I.zip_members(subset,spec['dataset_members']);out={};all_train=[]
 for name,count in zip(C.REGIONS,C.COUNTS):
  r=spec['regions'][name]
  I.require(type(r['count']) is int and r['count']==count and len(r['positions'])==count,'Fixed split count')
  I.require(all(type(i) is int and i>=0 for i in r['positions']) and len(set(r['positions']))==count,'Registered unique positions')
  base=r['original_split'];raw={}
  for label,width,suffix in (('images_u8',784,'images.u8'),('labels_u8',1,'labels.u8'),('indices_u32le',4,'indices.u32le')):
   body=b''.join(data[base+'.'+suffix][i*width:(i+1)*width] for i in r['positions'])
   I.require(I.exact(I.pin(body),r[label]),'Full registered slice bytes')
   writer.put('inputs/'+name+'.'+suffix,body);raw[label]=body
  actual=list(struct.unpack('<'+str(count)+'I',raw['indices_u32le']))
  I.require(I.exact(actual,r['official_indices']),'Exact official sample order')
  I.require(r['labels_used_as_input_or_training_target'] is False,'No class-label input')
  if base in ('train','validation'):all_train.extend(actual)
  out[name]=raw
 I.require(len(set(all_train))==96,'All new train/calibration roles disjoint')
 writer.json('ASSET_BEFORE.json',tokens)
 return full,out,tokens,spec
