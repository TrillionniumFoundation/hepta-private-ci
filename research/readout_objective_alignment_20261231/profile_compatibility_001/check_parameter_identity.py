import ast,base64,hashlib,io,json,pathlib,struct,sys,tarfile,zipfile
ROOT=pathlib.Path('/Users/qianqi/hepta-readout-r2-transfer/profile_trace_001')
ARCHIVE=ROOT/'training_seed271_initial.tar.gz'
EXPECTED_ARCHIVE='1ab993099dd0be33c78316837a4edd29f5377957fa7f7ae4f188a9eae40f4fd6'
EXPECTED_CHECKPOINT='c896435c592be5eab59f12d0045c684af2dae93dc6b34a7f454ae5dc67bbfaa2'
EXPECTED_INITIALIZER='a009c7ad20d62c2f179f429fa87ac59add1a40bd5bfb8432aa4a48a2d186e0e9'
EXPECTED_NATIVE='143327a76405958b17ccf3ea6f7c3db50b5f4f9efca4c7f339104562a7b39299'
ORDER=[('input',(4,5)),('bias',(8,)),('raw_gains',(8,2)),('links',(24,)),('initial_boundary',(8,)),('readout',(8,10)),('offset',(10,))]
def digest(x): return hashlib.sha256(x).hexdigest()
def read_npy(data):
 assert data[:6]==b'\x93NUMPY'
 version=tuple(data[6:8])
 assert version in [(1,0),(2,0)]
 size,begin=(struct.unpack('<H',data[8:10])[0],10) if version==(1,0) else (struct.unpack('<I',data[8:12])[0],12)
 header=ast.literal_eval(data[begin:begin+size].decode('latin-1').strip())
 assert header['descr']=='<f4' and header['fortran_order'] is False
 shape=header['shape']; count=1
 for d in shape: count*=d
 body=data[begin+size:]
 assert len(body)==count*4
 return shape,struct.unpack('<'+'f'*count,body),header
def main(q):
 archive=ARCHIVE.read_bytes()
 assert digest(archive)==EXPECTED_ARCHIVE
 with tarfile.open(fileobj=io.BytesIO(archive),mode='r:gz') as tar:
  checkpoint=tar.extractfile('training/results/qvi_271_selected.npz').read()
  epoch20=tar.extractfile('training/results/qvi_271_epoch20.npz').read()
 assert checkpoint==epoch20 and digest(checkpoint)==EXPECTED_CHECKPOINT
 all_values=[]; layout=[]
 with zipfile.ZipFile(io.BytesIO(checkpoint)) as z:
  for name,expected_shape in ORDER:
   shape,values,header=read_npy(z.read(name+'.npy'))
   assert shape==expected_shape
   layout.append({'field':name,'shape':list(shape),'source_dtype':header['descr'],'flat_start':len(all_values),'count':len(values)})
   all_values.extend(values)
 assert len(all_values)==166
 serialized=struct.pack('<166d',*all_values)
 initializer=base64.b64decode(q['initializer_base64'])
 native=base64.b64decode(q['native_base64'])
 assert len(initializer)==1328 and digest(initializer)==EXPECTED_INITIALIZER
 assert len(native)==1526 and digest(native)==EXPECTED_NATIVE
 assert native[:8]==b'HCSNQ001' and native[-1328:]==initializer
 assert serialized==initializer
 result={'kind':'static_checkpoint_parameter_identity_not_model_execution','archive_sha256':EXPECTED_ARCHIVE,'checkpoint_member':'training/results/qvi_271_selected.npz','checkpoint_sha256':EXPECTED_CHECKPOINT,'selected_equals_epoch20_bytes':True,'parameter_count':166,'parameter_layout':layout,'serialization':'source little-endian float32 values exactly widened then packed as 166 little-endian float64 values','derived_initializer_sha256':digest(serialized),'matches_current_reflected_initializer_all_bytes':True,'native_raw_model_sha256':digest(native),'native_parameter_payload_matches_initializer':True,'frozen_body_parameter_count':76,'frozen_body_bytes':608,'frozen_body_sha256':digest(initializer[:608]),'readout_parameter_count':90,'readout_bytes':720,'readout_sha256':digest(initializer[608:]),'physics_buffers_compared':False,'forward_compatibility_proved':False,'new_model_forward_calls':0,'new_model_fit_calls':0,'official_test_loaded':False,'library_dependencies':'Python standard library only; no Torch/NumPy/model import or pickle loading'}
 out=json.dumps(result,indent=2)+'\n'
 (ROOT/'CHECKPOINT_PARAMETER_IDENTITY.json').write_text(out)
 for name,blob in [('initializer.f64le',initializer),('trained_raw.hcsnq',native)]:
  dest=ROOT/name
  if dest.exists(): assert dest.read_bytes()==blob
  else: dest.write_bytes(blob)
 print(json.dumps({'result_path':str(ROOT/'CHECKPOINT_PARAMETER_IDENTITY.json'),'sha256':digest(out.encode()),'all_166_parameter_bytes_equal':True,'model_forward_calls':0}))
if __name__=='__main__': main(json.load(sys.stdin))
