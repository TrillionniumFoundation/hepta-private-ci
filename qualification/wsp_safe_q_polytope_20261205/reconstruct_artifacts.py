"""Reconstruct two original records exactly from semantic publication parts."""
import base64
import hashlib
import json
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent


def artifact_bytes(name):
    direct=HERE/name
    if direct.is_file():return direct.read_bytes()
    publication=json.loads((HERE/'PACKAGING_V2.json').read_bytes())
    matches=[e for e in publication['entries'] if e['original_path']==name]
    assert len(matches)==1
    entry=matches[0];parts=[]
    for part in entry['parts']:
        raw=(HERE/part['path']).read_bytes()
        assert len(raw)==part['bytes'] and hashlib.sha256(raw).hexdigest()==part['sha256']
        parts.append(raw)
    if entry['representation']=='method_records':
        result=json.loads(parts[0])
        assert 'methods' not in result
        result['methods']={'adam':json.loads(parts[1]),'fista':json.loads(parts[2])}
        raw=(json.dumps(result,sort_keys=True,separators=(',',':'),ensure_ascii=False)+'\n').encode()
    else:
        assert entry['representation']=='transport_records_and_binary'
        result,stdin=json.loads(parts[0]),json.loads(parts[1])
        assert result['request']['stdin'] is None and stdin['base64'] is None
        assert len(parts[2])==stdin['bytes'] and hashlib.sha256(parts[2]).hexdigest()==stdin['sha256']
        stdin['base64']=base64.b64encode(parts[2]).decode()
        result['request']['stdin']=json.dumps(stdin,separators=(',',':'),ensure_ascii=False)
        raw=(json.dumps(result,separators=(',',':'),ensure_ascii=False)+'\n').encode()
    assert len(raw)==entry['original_bytes'] and hashlib.sha256(raw).hexdigest()==entry['original_sha256']
    return raw


def main():
    publication=json.loads((HERE/'PACKAGING_V2.json').read_bytes())
    records=[]
    destination=Path(sys.argv[1]) if len(sys.argv)>1 else None
    for entry in publication['entries']:
        raw=artifact_bytes(entry['original_path'])
        if destination is not None:
            path=destination/entry['original_path'];path.parent.mkdir(parents=True,exist_ok=True)
            with path.open('xb') as stream:stream.write(raw)
        records.append({'path':entry['original_path'],'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()})
    print(json.dumps({'status':'PASS_EXACT_ORIGINAL_RECORDS','records':records,'model_calls':0,'optimizer_calls':0},sort_keys=True))


if __name__=='__main__':main()
