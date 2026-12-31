"""Independent byte/shape/source-data joins; no unpickling or model execution."""
import io,math,struct,zipfile
import pc_contract as C
import pc_io as I
import pc_saved_arithmetic as A

def parameter_shapes(kind):
 if kind=='mlp':
  return [('encoder.weight',[41,784]),('encoder.bias',[41]),('body.weight',[41,41]),('body.bias',[41]),('decoder.weight',[784,41]),('decoder.bias',[784])]
 rows=[('stem.input_projection.weight',[32,28]),('stem.input_projection.bias',[32])]
 for layer in range(2):
  for part in ('drive','time','gate','out'):
   rows += [(f'stem.blocks.{layer}.{part}.weight',[32,32]),(f'stem.blocks.{layer}.{part}.bias',[32])]
 return rows+[('decoder.0.weight',[64,128]),('decoder.0.bias',[64]),('decoder.2.weight',[784,64]),('decoder.2.bias',[784])]

def assets_and_cache(source,bodies):
 spec=I.parse((source/'INPUT_CONTRACT.json').read_bytes());archives={};before=I.parse(bodies['ASSET_BEFORE.json'])
 I.require(I.exact(before,I.parse(bodies['ASSET_AFTER.json'])),'Same actual complete input generation')
 for kind,d in C.ARCHIVES.items():
  body=bodies['assets/'+kind+'.zip'];I.require(I.exact(I.pin(body),{k:d[k] for k in ('bytes','sha256')}),'Whole original asset archive')
  for k in ('path','bytes','sha256'):I.require(I.exact(before[kind][k],d[k]),'Actual asset location and pin')
  archives[kind]=I.zip_members(body,I.parse((source/'inputs'/(kind.upper()+'_MEMBERS.json')).read_bytes()))
 data=I.zip_members(archives['private']['data/fashion_subset.zip'],spec['dataset_members'])
 caches={};official=[]
 for region,n in zip(C.REGIONS,C.COUNTS):
  r=spec['regions'][region];I.require(type(r['count']) is int and r['count']==n,'Fixed role count')
  for suffix,width,key in (('images.u8',784,'images_u8'),('labels.u8',1,'labels_u8'),('indices.u32le',4,'indices_u32le')):
   expected=b''.join(data[r['original_split']+'.'+suffix][i*width:(i+1)*width] for i in r['positions'])
   actual=bodies['inputs/'+region+'.'+suffix]
   I.require(actual==expected and I.exact(I.pin(actual),r[key]),'Each complete registered slice')
  ids=list(struct.unpack('<'+str(n)+'I',bodies['inputs/'+region+'.indices.u32le']))
  I.require(I.exact(ids,r['official_indices']) and r['labels_used_as_input_or_training_target'] is False,'Registered official identities and no label target')
  if region!='diagnostic_test':official.extend(ids)
  pixel=bodies['inputs/'+region+'.images.u8'];expected_input=b''.join(struct.pack('<f',x/255) for x in pixel)
  fields,shapes,context=A.tensor_bundle(bodies,'cache_'+region)
  I.require(set(fields)=={'images','z0','h0'} and I.exact(shapes,{'images':[n,28,28],'z0':[n,128],'h0':[n,64]}),'Whole encoded-state registry')
  I.require(fields['images']==expected_input,'Exact original u8 to F32 target/input')
  I.require(all(0<=v<=A.UNIT for v in A.integers(fields['z0'])) and all(abs(v)<=A.UNIT for v in A.integers(fields['h0'])),'Original state/hidden range')
  I.require(context['stage']=='complete_encoder' and context['role']==region and context['full_rows']==28 and type(context['full_rows']) is int and context['encoded_once'] is True,'Full encoder role and computation progress')
  I.require(I.exact(context['input'],r['images_u8']),'Cache exact input pin');caches[region]=(fields,shapes,context)
 I.require(len(official)==96 and len(set(official))==96,'New train/fit/gate disjoint official samples')
 before_w,shape_w,_=A.tensor_bundle(bodies,'FROZEN_WEIGHTS_BEFORE');after_w,after_s,_=A.tensor_bundle(bodies,'FROZEN_WEIGHTS_AFTER')
 I.require(I.exact(before_w,after_w) and I.exact(shape_w,after_s),'All original loaded parameters unchanged')
 expected=set();models=I.parse(bodies['MODELS.json'])
 for name,kind in (('hcsn','hcsn_state'),('mlp','mlp')):
  cfg=I.parse(archives['public']['results/'+kind+'.config.json']);I.require(I.exact(models['configuration'][name],cfg),'Complete original model configuration')
  checkpoint=archives['private']['results/'+kind+'.pt']
  I.require(I.exact(I.pin(checkpoint),{k:cfg['checkpoint'][k] for k in ('bytes','sha256')}),'Exact trained original checkpoint')
  with zipfile.ZipFile(io.BytesIO(checkpoint)) as z:
   I.require(z.read(kind+'/byteorder')==b'little','Checkpoint byte order')
   for k,(field,shape) in enumerate(parameter_shapes(kind)):
    raw=z.read(kind+'/data/'+str(k));key=name+'/'+field;expected.add(key)
    I.require(raw==before_w[key] and len(raw)==4*math.prod(shape) and I.exact(shape_w[key],shape),'Every loaded tensor equals original checkpoint storage')
 I.require(set(before_w)==expected,'Complete original parameter coverage')
 for k,v in {'hcsn_type_loads':1,'checkpoint_loads':2,'original_model_instances':2,'refiner_parameters':6240,'selector_parameters':262,'old_parameters_trainable':0}.items():
  I.require(type(models[k]) is int and models[k]==v,'Typed model count')
 I.require(models['class_labels_used'] is False,'No class-label training')
 return caches,archives

def learnable_parameters(bodies,name):
 fields,shapes,context=A.tensor_bundle(bodies,name);expected={}
 for prefix,rows in (('refiner',C.REFINER_SHAPES),('selector',C.SELECTOR_SHAPES)):
  for n,s in rows:expected[prefix+'/'+n]=list(s)
 I.require(I.exact(shapes,expected) and set(fields)==set(expected),'Exact 6502 learned parameters')
 I.require(type(context['refiner_seed']) is int and context['refiner_seed']==2955 and context['original_models_trainable'] is False,'Registered initialization context')
 return fields
