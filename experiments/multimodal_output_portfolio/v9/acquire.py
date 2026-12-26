"""Same-event audio + video. Cite Cao et al., CREMA-D, ODbL 1.0 / DbCL 1.0."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
from pathlib import Path
import urllib.request as web,numpy as np,json,hashlib,csv,io,subprocess,concurrent.futures as cf,time,sys,threading
D=Path(sys.argv[1]).resolve()
D.mkdir(parents=True,exist_ok=False,mode=0o700)
os.chdir(D)
errors=[]

D.mkdir(exist_ok=True,parents=True)
REV='1658cd342dff90010aa843eaeebd53610a08b1dc'
RAW='https://raw.githubusercontent.com/CheyneyComputerScience/CREMA-D/'+REV+'/'
MEDIA='https://media.githubusercontent.com/media/CheyneyComputerScience/CREMA-D/'+REV+'/'
def sha(x):return hashlib.sha256(x).hexdigest()
def fetch(url):
 for k in range(3):
  try:
   with web.urlopen(url,timeout=17) as fd:return fd.read()
  except Exception as err:
   errors.append((url.split('/')[-1],k,str(err)[:130]))
   if k==2:raise
   time.sleep(2+k)
meta=fetch(RAW+'processedResults/summaryTable.csv')
assert sha(meta)=='fb0e382700d32c0d9adc0c6815292215a36bcf912f2657048862c91e3bd2b317'
rows={r['FileName']:r for r in csv.DictReader(io.StringIO(meta.decode('utf8')))}
words=['TSI','IWL']; emos=['ANG','HAP','SAD','NEU']
actors=list(range(1065,1092))
def task(key):
 name='VideoFlash/'+key+'.flv'
 dst=D/(key+'.npz')
 if dst.exists():raise RuntimeError('nonempty acquisition root')
 try:
  r=fetch(RAW+name).decode().splitlines()
  h=r[1].split(':')[-1];size=int(r[2].split()[-1])
  b=fetch(MEDIA+name)
  assert sha(b)==h and len(b)==size and b[:3]==b'FLV'
  def out(cmd):
   a=subprocess.run(['ffmpeg','-loglevel','error','-threads','1','-filter_threads','1','-i','pipe:0']+cmd+['pipe:1'],input=b,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=17)
   if a.returncode:raise RuntimeError(a.stderr[:160])
   return a.stdout
  v=np.frombuffer(out(['-an','-vf','fps=24:start_time=0,scale=32:24:flags=area','-f','rawvideo','-pix_fmt','gray']),'u1').reshape(-1,24,32)
  a=np.frombuffer(out(['-vn','-af','aresample=8000:async=1:first_pts=0','-ac','1','-f','s16le']),'<i2')
  n=min(len(a),len(v)*8000//24);assert n>=2500,(len(a),len(v),n)
  # shared relative clip clock, twelve frames, plus distinct central frame
  iv=np.floor(n*24/8000*np.r_[(np.arange(12)+.5)/12,.5]).astype(int)
  if len(np.unique(iv))!=13:
   avail=np.setdiff1d(np.arange(n*24//8000),iv[:12]);iv[12]=avail[np.argmin(abs(avail-iv[12]))]
  assert len(np.unique(iv))==13,(n,iv)
  assert max(iv[:5])<iv[12]<min(iv[6:12]),('separation',n,iv)
  assert int(n*19.5/48)+160<=min(n/2,int(n*24.5/48)-160),('audio',n)
  planes=v[iv,2:22,6:26]
  # central square crop. Downsampling preserves separate still.
  video=planes.reshape(13,10,2,10,2).mean((2,4)).round().astype('u1')
  # normalized event time spectrogram. 48 frame centers x 40 frequency bands.
  tt=np.floor(n*(np.arange(48)+.5)/48).astype(int)
  cut=a[np.clip(tt[:,None]+np.arange(-160,160),0,n-1)].astype(float)/32768.
  sp=abs(np.fft.rfft(cut*np.hanning(320)))[:,1:].reshape(48,40,4)
  mag=np.sqrt((sp**2).mean(2));spec=np.rint(np.clip((np.log(mag+1e-5)+11.6)*15.,0,255)).astype('u1')
  np.savez_compressed(dst,video=video,spec=spec,iv=iv,na=len(a),nv=len(v),n=n,size=size,h=h)
  return 'new'
 except Exception as e:return 'fail '+key+' '+str(e)[:130]
def collect(keys):
 allrows=[];y=[];vv=[];aa=[]
 for key in keys:
  fp=D/(key+'.npz')
  if not fp.exists():continue
  r=rows[key];o,w,u,l=key.split('_');z=np.load(fp)
  allrows.append([key,str(z['h']),int(z['size']),int(z['na']),int(z['nv']),int(z['n']),z['iv'].tolist()])
  vv.append(z['video']);aa.append(z['spec']);y.append([int(o)-1001,words.index(w),emos.index(u)])
 if not allrows:return
 np.savez_compressed(D/'events.npz',labels=np.array(y,'u1'),V=np.stack(vv),A=np.stack(aa))
 (D/'sources.json').write_text(json.dumps({'revision':REV,'summary_sha256':sha(meta),'words':words,'emotions':emos,'clips':allrows},separators=(',',':')))
 for f in ['events.npz','sources.json']:
  x=(D/f).read_bytes();print(f,len(x),sha(x),flush=True)
if __name__=='__main__':
 keys=[f'{a}_{w}_{u}_XX' for a in actors for w in words for u in emos]
 print('absent',[k for k in keys if k not in rows],flush=True)
 keys=[k for k in keys if k in rows]
 with cf.ThreadPoolExecutor(3) as pool:
  for j,x in enumerate(pool.map(task,keys)):
   if x.startswith('fail') or j%24==0:print(j,x,flush=True)
 collect(keys)
 (D/'errors.json').write_text(json.dumps(errors))
 print('errors',len(errors),flush=True)



