# Run after pocket.py. Terminal labels and scores are never used by the planner to construct the contrast.
import struct,subprocess
private=np.load(io.BytesIO(gzip.decompress(base64.b64decode(cfg['aux']))))
assert np.array_equal(private['A_z'],expect.numpy())
assert np.array_equal(private['A_ix'],np.array(ix)-32)
def pack_row(a):return np.asarray(a,dtype='<f8').tobytes()
X=hidden(t,origin).double()
direction=(X[torch.arange(len(Y)),Y]-X.mean(1)).mean(0).numpy()
packet=bytearray(b'WSP15RAW'+source+pack_row(direction))
for k in ['M','beta','alpha','V']:packet+=pack_row(private[k])
j=0
for i,ts in enumerate(private['A_t']):
 packet+=struct.pack('<q',int(ts))+pack_row(private['A_pay'][i])
 if i not in private['A_ix']:packet+=b'\x00';continue
 packet+=b'\x01'+pack_row(private['A_cost'][j])+pack_row(private['A_z'][j])+H[j].numpy().astype('<f4').tobytes()
 j+=1
assert j==399
m=D/cfg.get('build','runtime')/'wsp15'
for name,v in [('merge',b''.join(blocks)),('preview',packet)]:
 env={**os.environ,'LD_LIBRARY_PATH':str(m)}
 out=subprocess.run([str(m/name)],input=v,capture_output=True,timeout=150,env=env)
 print(name,'status',out.returncode,'input size',len(v),'digest',sha(v),'exe',sha((m/name).read_bytes()))
 print(out.stderr.decode()[:11000],out.stdout.decode()[:11000])
 assert out.returncode==0
assert pin(cfg['latest']['path'],sha(source))==source
print('COMPLETED')
