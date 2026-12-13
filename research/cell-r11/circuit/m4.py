"""Build new nonoverlapping M4 episodes from a verified Git blob."""
import csv,io,hashlib,sys,subprocess,concurrent.futures
from extract import extract,save,np
OID='8c30294d79ac2b2f4c71b2769b74057d86143fbf'
def job(row):
    name,*arr=row
    v=np.array([float(x)for x in arr if x not in ('','NA')])
    assert np.isfinite(v).all()
    return [name,name,extract(v,name)[0]]
def run(repo,start,count):
    b=subprocess.check_output(['git','-C',repo,'cat-file','blob',OID])
    assert hashlib.sha1(b'blob '+str(len(b)).encode()+bytes(1)+b).hexdigest()==OID
    rows=list(csv.reader(io.StringIO(b.decode())))[start:start+count]
    assert [r[0]for r in rows]==['H'+str(i) for i in range(start,start+count)] and start>48
    with concurrent.futures.ProcessPoolExecutor(3) as ex: save('hour'+str(start),list(ex.map(job,rows)))
if __name__=='__main__':run(sys.argv[1],int(sys.argv[2]),int(sys.argv[3]))
