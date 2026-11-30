import numpy as np,zipfile,hashlib,lzma,json,io,struct,re,collections
from PIL import Image
from pathlib import Path
p=Path('/tmp/hcsn81306-official-raw-flickr');dest=Path('/dev/shm/hcsn81306-raw-e2e');dest.mkdir(exist_ok=True)
names=(p/'runtime/names.txt').read_text().splitlines()
with zipfile.ZipFile(p/'Flickr8k_text.zip') as f:txt=f.read('Flickr8k.token.txt').decode('utf8',errors='replace')
rows={}
for line in txt.splitlines():
 tag,sep,sent=line.partition('\t')
 if not sep:continue
 name,i=tag.rsplit('#',1);rows[name,int(i)]=re.findall(r"[a-z0-9]+(?:'[a-z]+)?",sent.lower())
c=collections.Counter(w for name in names[:6000] for i in range(5) for w in rows[name,i]);idx={t:i+3 for i,t in enumerate(sorted(c,key=lambda t:(-c[t],t))[:1021])}
# A maximum of 24 true order-bearing positions, with CLS added by the encoder at its interface.
tok=np.zeros((40000,24),dtype='<u2')
for i,name in enumerate(names):
 for j in range(5):
  v=[idx.get(w,1) for w in rows[name,j][:24]];tok[5*i+j,:len(v)]=v
with zipfile.ZipFile(p/'Flickr8k_Dataset.zip') as f:
 by={Path(v.filename).name:v for v in f.infolist() if v.filename.lower().endswith('.jpg') and '__MACOSX' not in v.filename}
 pix=np.empty((8000,64,3),'u1')
 for i,k in enumerate(names):
  with Image.open(io.BytesIO(f.read(by[k]))) as im:
   ar=np.asarray(im.convert('RGB').resize((64,64),Image.Resampling.BILINEAR),dtype='f8')
  pix[i]=np.rint(ar.reshape(8,8,8,8,3).mean(axis=(1,3))).reshape(64,3).astype('u1')
m={}
for kind,ids in [('fit',slice(0,7000)),('test',slice(7000,8000))]:
 subpix=pix[ids];subwords=tok[5*ids.start:5*ids.stop];f=dest/('natural-'+kind+'.npz');np.savez_compressed(f,image=subpix,words=subwords)
 for bit in [4,5,6,8]:
  x=np.rint(subpix.astype('f8')*(2**bit-1)/255).astype('u1');x0=np.packbits(((x.reshape(-1,1)>>np.arange(bit,dtype='u1'))&1).ravel(),bitorder='little').tobytes()
  counts=(subwords!=0).sum(1).astype('u1');w=subwords[subwords!=0];wbits=np.packbits(((w[:,None]>>np.arange(10,dtype='u2'))&1).ravel().astype('u1'),bitorder='little').tobytes()
  body=struct.pack('>IIBII',len(x),len(w),bit,len(x0),len(wbits))+x0+counts.tobytes()+wbits
  data=lzma.compress(body,preset=4);(dest/f'packed-{kind}-{bit}.xz').write_bytes(data)
  m[f'{kind}_{bit}']=dict(bytes=len(data),sha256=hashlib.sha256(data).hexdigest(),text_tokens=len(w),photo_channels=x.size)
print(json.dumps(m));(dest/'packs.json').write_text(json.dumps(m,indent=2)+'\n')
