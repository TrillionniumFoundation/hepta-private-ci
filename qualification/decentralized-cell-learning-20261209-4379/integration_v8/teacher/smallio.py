"""Deserialize one trajectory at a time, preserving original JSON order, inputs and git identity."""
from learner import *
import traces,gc,ctypes
def iter_json(b):
    s=b.decode('utf8')
    decoder=json.JSONDecoder()
    i=0
    def nonspace(i):
        while i<len(s) and s[i].isspace():i+=1
        return i
    i=nonspace(0); assert s[i]=='[';i=nonspace(i+1)
    while s[i]!=']':
        x,i=decoder.raw_decode(s,i)
        yield x
        i=nonspace(i)
        if s[i]==']':break
        assert s[i]==','
        i=nonspace(i+1)
    assert s[i]==']' and nonspace(i+1)==len(s)
def streaming_raw():
    for file,oid in P['blobs'].items():
        body=source('historical_trajectories/'+file)
        h=hashlib.sha1(b'blob '+str(len(body)).encode()+b'\0');h.update(body)
        assert h.hexdigest()==oid
        dom=file[:-5].split('-')[-1];teacher='g' if file.startswith('gpt') else 's'
        for t in iter_json(body):
            profile=sha('hepta4379tauV1|'+dom+'|'+t['info']['task']['user_id'])
            yield dom,teacher,profile,t
        del body
        gc.collect();ctypes.CDLL(None).malloc_trim(0)
traces.raw=streaming_raw
