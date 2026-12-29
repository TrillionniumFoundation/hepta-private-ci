"""Materialize the eight output weights with HIA. Reopen them from an independent process."""
from pathlib import Path
from collections import Counter
from fractions import Fraction as R
from zipfile import ZipFile
from io import BytesIO
import ctypes as C
import tempfile,os,sys,time,resource,struct,json,subprocess
from ..byte_universal_20261229.model import Cell,Model,ARMS,Q,np,need,fingerprint
from ..byte_universal_20261229.run import DOC as UNIVERSAL,write,pins,segments,LAGS

DOC=UNIVERSAL.with_name('hcsn_byte_mass_20261229')
SRC=Path(__file__).resolve().parent
RANGE=1<<52
LABELS=('wb','maturity','mean','pair')
FILE=21504
DT=np.dtype([('mass','<u8'),('total','<u8'),('expert','<f8',(4,))])
LOCKS={'dev':'1f1531b4cf28afd88a5dad06461a0653c281137ab88f7210157e94d31dbaf5bd',
       'new':'71935591142aa9f53ec0c4a026f6580b7487ad79925bf233bce94bbc04647db1'}


def lower():
    v=R(RANGE)*(1-R(338,2*Q))**7/(289*(57+R(384,2*Q))**6)-R(7,2)
    need(v>450,'prior bound')
    return dict(numerator=v.numerator,denominator=v.denominator,prior_lower=451)


def verify_files():
    pins()
    for name,h in LOCKS.items():
        source=UNIVERSAL/('' if name=='dev' else name)/'SHA256SUMS'
        need(fingerprint(source.read_bytes())==h,'original seal')
        for entry in source.read_text().splitlines():
            digest,p=entry.split('  ',1)
            parts=Path(p).parts
            target=UNIVERSAL.joinpath(*parts[2:]) if parts[0]=='research' else SRC.with_name(parts[2]).joinpath(*parts[3:])
            need(fingerprint(target.read_bytes())==digest,'original file '+p)


class Bank:
    def __init__(self,folder):
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_core_api import build_core
        self.work=folder.resolve()
        self.kernel=self.work/'mass.so'
        src=(SRC/'mass.hepta').read_bytes()
        r=build_core(assemble_program(src),self.kernel,backend='native',kind='shared',
               foreign_buffer_exports=(('materialize',64),('read_mass',16448)))
        need(r['ok'] and fingerprint(self.kernel.read_bytes())==r['artifact_sha256'],'build')
        self.info={k:r[k] for k in ('target','profile','implementation_sha256','machine_text_bytes',
               'artifact_sha256','artifact_bytes','core_sha256')}
        self.info['source']=fingerprint(src)
        self.lib=C.CDLL(str(self.kernel))
        self.emit=self.lib.materialize
        self.emit.argtypes=(C.c_void_p,C.c_uint64)*2
        self.emit.restype=C.c_uint32
        self.dense=self.lib.read_mass
        self.dense.argtypes=(C.c_void_p,C.c_uint64)*3+(C.c_uint64,)
        self.dense.restype=C.c_uint32
        self.cold=self.work/'cold'
        subprocess.run(['g++','-std=c++17','-O3','-ffp-contract=off','-Wall','-Wextra','-Werror',
                        str(SRC/'cold.cpp'),'-o',str(self.cold),'-ldl'],check=True)
        self.info.update(cpp=fingerprint((SRC/'cold.cpp').read_bytes()),
             compiler=subprocess.check_output(['g++','--version'],text=True).splitlines()[0],
             executable=fingerprint(self.cold.read_bytes()))
        self.out=C.create_string_buffer(64)
        self.model=Model(self.work)

    def weights(self,issued):
        _,rows,_=issued
        need(1<=len(rows)<=7,'orders')
        raw=[round(z[2][-1]*Q) for z in rows]
        need(all(0<=x<Q for x in raw),'lambda')
        source=struct.pack('<7Q',*([0]*(7-len(raw))+raw[::-1]))
        need(self.emit(source,len(source),self.out,64)==0,'mass')
        return self.out.raw

    def check(self,path,spans):
        need(self.info['executable']==fingerprint(self.cold.read_bytes()) and
             self.info['artifact_sha256']==fingerprint(self.kernel.read_bytes()),'program identity')
        need(len(spans)==16 and all(len(v)==385 for v in spans),'windows')
        r=subprocess.run([self.cold,path,self.kernel],input=b''.join(spans),capture_output=True,timeout=120)
        need(r.returncode==0 and len(r.stdout)==64+FILE*DT.itemsize,
             'cold replay '+r.stderr[:180].decode(errors='replace'))
        return r.stdout


def case(bank,spans,prior):
    start=time.monotonic()
    path=bank.work/'weights.bin'
    stream=open(path,'xb')
    def take(body,prefix=b''):
        c=Cell(bank.model)
        for x in prefix:c.consume(x)
        for i,x in enumerate(body[:-1]):
            c.consume(x)
            record=c.issue()
            stream.write(bank.weights(record))
            c.score(record,body[i+1])
    with stream:
        for b in spans:
            take(b[:257])
            take(b[256:])
        for j,b in enumerate(spans):
            for pre in (b[:64],spans[j-1][:64],b''):take(b[64:],pre)
        stream.flush()
        os.fsync(stream.fileno())
    elapsed=time.monotonic()-start
    wire=path.read_bytes()
    need(len(wire)==FILE*64,'weights')
    h=fingerprint(wire)
    m=np.frombuffer(wire,'<u8').reshape(FILE,8)
    need((m<=RANGE).all() and (m[:,-1]>=451).all() and (m.sum(1)==RANGE).all(),'conservation')
    then=time.monotonic()
    raw=bank.check(path,spans)
    native_time=time.monotonic()-then
    need(fingerprint(path.read_bytes())==h,'weight drift')
    path.unlink()
    evident=struct.unpack_from('<8Q',raw)
    names=('vectors','layers','nonzero_foreground','min_prior','max_prior','min_mass','max_mass','outputs')
    result=dict(zip(names,evident))
    need(evident[0]==FILE and evident[-1]==FILE*256 and evident[2]==np.count_nonzero(m[:,:7]) and
         evident[3]==m[:,-1].min() and evident[4]==m[:,-1].max(),'counts')
    a=np.frombuffer(raw,DT,offset=64)
    need((a['mass']>0).all() and (a['mass']<=a['total']).all() and
         (a['total']<=RANGE*1024).all() and (a['total']>=RANGE).all(),'normalization')
    score=-np.log(np.column_stack([a['expert'],a['mass']/a['total']]))
    need(np.isfinite(score).all() and (score>=-1.e-12).all(),'losses')
    indices=[ARMS.index(n) for n in LABELS+('native',)]
    full=score[:6144].mean(0)
    x=score[6144:].reshape(16,3,320,5)
    err=[np.abs(full-np.asarray(prior['whole'])[indices])]
    for k in LAGS:
        ur=x[:,:,k:k+64].mean(2)
        expected=np.asarray(prior['lags'][str(k)])[:,:,indices]
        err.extend(abs(ur-expected).reshape(-1,5))
    delta=np.max(err,axis=0)
    need(delta[:4].max()<2e-11 and delta[4]<3e-7,'original scores '+str(delta))
    d=np.abs(score[:,-1]-score[:,-2])
    result.update(bytes=len(wire),weight_sha256=h,response_sha256=fingerprint(raw),
          emit_seconds=elapsed,cold_seconds=native_time,full=full.tolist(),
          largest_mean_delta=delta.tolist(),largest_target_delta=float(d.max()),sum_delta=float(d.sum()))
    return result


def run(mode,archive,out):
    start=time.monotonic()
    verify_files()
    need(mode in LOCKS and sys.byteorder=='little' and DT.itemsize==48,'platform')
    index=json.loads((UNIVERSAL/mode/'INDEX.json').read_bytes())
    data=archive.read_bytes()
    need(fingerprint(data)==index['source'],'archive')
    out.mkdir(exist_ok=False)
    m=lower()
    receipts=[]
    with tempfile.TemporaryDirectory(dir=out) as scratch,ZipFile(BytesIO(data)) as z:
        bank=Bank(Path(scratch))
        for i,f in enumerate(index['files']):
            b=(UNIVERSAL/mode/f['cases']).read_bytes()
            need(fingerprint(b)==f['sha256'],'case')
            spans=segments(z,f['source'])
            r=case(bank,spans,json.loads(b))
            r.update(language=f['source']['language'],group=f['source']['group'])
            receipts.append(r)
            write(out/f'{i:02d}.json',r)
            print(mode,i+1,r['largest_target_delta'],flush=True)
    used=bank.model.stats
    need(used==index['traffic'],'traffic replay')
    values={k:sum(row[k] for row in receipts) for k in ('vectors','layers','nonzero_foreground','outputs','bytes')}
    need(values['layers']==used['emits'] and values['vectors']==used['reads'],'layer totals')
    result=dict(locks=LOCKS,mode=mode,files=len(receipts),build=bank.info,pulse=bank.model.receipt,
                proof=m,traffic=values,labels=list(LABELS)+['mass'],elapsed=time.monotonic()-start,
                own_cpu=time.process_time(),rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                child_cpu=sum(resource.getrusage(resource.RUSAGE_CHILDREN)[:2]),
                child_peak_kib=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
                mean_loss=np.mean([r['full'] for r in receipts],axis=0).tolist(),
                min_prior=min(r['min_prior'] for r in receipts),
                max_delta=max(r['largest_target_delta'] for r in receipts),
                mean_delta=sum(r['sum_delta'] for r in receipts)/values['vectors'],
                largest_mean_delta=np.max([r['largest_mean_delta'] for r in receipts],axis=0).tolist())
    write(out/'INDEX.json',result)


if __name__=='__main__':
    run(sys.argv[1],*map(Path,sys.argv[2:]))
