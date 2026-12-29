import runpy,json
from pathlib import Path
d=runpy.run_path(str(Path(__file__).with_name('delta113.py')))
def material():
    a,b=d['raw'][1542:3084],d['load']()
    entries=[[],[]]
    routes=[]
    for i,(src,dst) in enumerate(((a,b),(b,a))):
        p=d['encode'](d['canonical'](src,1),d['canonical'](dst,1),24)
        m=d['descriptor'](src,1,dst,1,24,p)
        for host,blob in ((i,src),(i,m),(1-i,p)):
            entries[host].append([d['digest'](blob),blob.hex()])
        routes.append(dict(source=d['digest'](src),target=d['digest'](dst),root=d['digest'](m)))
    return entries,routes
if __name__=='__main__':
    print(json.dumps(material()))
