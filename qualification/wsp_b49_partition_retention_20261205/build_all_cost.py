"""Build a post-execution portable all-cost witness from the eight retained native responses."""
from pathlib import Path
import argparse
import gzip
import hashlib
import json
import os
import resource
import time
import verify_all_cost as checker


def encode(value):return (json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
def sha(raw):return hashlib.sha256(raw).hexdigest()


def main():
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);p.add_argument('--source-seal',type=Path,required=True);p.add_argument('--sha256',required=True);a=p.parse_args()
    start,cpu=time.monotonic(),time.process_time();resource.setrlimit(resource.RLIMIT_AS,(1<<30,1<<30));resource.setrlimit(resource.RLIMIT_CPU,(55,55));os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    seal_raw=a.source_seal.read_bytes();checker.need(sha(seal_raw)==a.sha256,'source seal');seal=json.loads(seal_raw)
    for name,pin in seal['sources'].items():checker.need(sha((a.root/name).read_bytes())==pin,'source identity')
    result_path=a.root/'endpoint-results-recovery-v1/RESULT.json';result_raw=result_path.read_bytes();checker.need(sha(result_raw)=='c7a24c9f046c5712e534872193616da912e51505992bf52026a7ae7f839c3899','native result identity');result=json.loads(result_raw)
    checker.need(result['status']=='COMPLETE' and result['native_calls_validated']==8,'complete eight calls')
    lookup={};sources=[];raw_pins=[]
    for arm in result['arms']:
        for call in arm['calls']:
            record=call['response'];raw=Path(record['path']).read_bytes();stdout=gzip.decompress(raw)
            checker.need(len(raw)==record['bytes'] and sha(raw)==record['sha256'] and sha(stdout)==record['uncompressed_sha256'],'exact native response bytes')
            response=json.loads(stdout);checker.need(response['candidate_sha256']==arm['candidate_sha256'],'native candidate identity')
            lookup[arm['id'],call['law']]=response['quality']['worlds']
            sources.append({'arm':arm['id'],'law':call['law'],'response':record,'request_sha256':response['request_sha256']})
            raw_pins.append((Path(record['path']),record['sha256']))
    certificate={'schema':'hepta-belief-fixed-graph-all-real-cost-v1','endpoint_result_sha256':sha(result_raw),
                 'baseline_sha256':result['baseline_sha256'],'candidates':{a['id']:a['candidate_sha256'] for a in result['arms']},'native_sources':sources,'worlds':[]}
    for ordinal in range(2):
        base=lookup['original_direct','stored_normalized'][ordinal]
        world={'world_id':base['world_id'],'public_sha256':base['public_sha256'],'graph_sha256':{},'rows':[]}
        for law in checker.LAWS:world['graph_sha256'][law]=lookup['original_direct',law][ordinal]['environment_graph_sha256']
        for i,row in enumerate(base['rows']):
            out={'native_state_index':i,'state_sha256':row['state_sha256'],'state_key_hex':row['state_key_hex'],'legal':row['legal'],
                 'scores':{'baseline':row['baseline_scores_f64_le_hex']},'laws':{}}
            for law in checker.LAWS:
                original=lookup['original_direct',law][ordinal]['rows'][i]
                out['laws'][law]={'endpoint_f64_le_hex':original['endpoint_f64_le_hex'],'branches':original['branches']}
                for arm in checker.ARMS:
                    other=lookup[arm,law][ordinal]['rows'][i]
                    for key in ('state_sha256','state_key_hex','legal','baseline_scores_f64_le_hex'):
                        checker.need(other[key]==row[key],'shared state and baseline words')
                    for key in ('endpoint_f64_le_hex','branches'):
                        checker.need(other[key]==original[key],'common law/fee graph across all arms')
                    words=other['candidate_scores_f64_le_hex']
                    if arm in out['scores']:checker.need(out['scores'][arm]==words,'cross-law score identity')
                    out['scores'][arm]=words
            world['rows'].append(out)
        certificate['worlds'].append(world)
    verdict=checker.verify(certificate);verdict['corruption_controls']=checker.corruption_controls(certificate)
    output=a.root/'all-c-certificate-v1';output.mkdir(exist_ok=False)
    blob=gzip.compress(encode(certificate),compresslevel=9,mtime=0);(output/'CERTIFICATE.json.gz').write_bytes(blob)
    for path,pin in raw_pins:checker.need(sha(path.read_bytes())==pin,'source response unchanged')
    for name,pin in seal['sources'].items():checker.need(sha((a.root/name).read_bytes())==pin,'source code unchanged')
    checker.need(a.source_seal.read_bytes()==seal_raw and result_path.read_bytes()==result_raw,'seals unchanged')
    verdict.update(source_seal_sha256=a.sha256,certificate_sha256=sha(blob),certificate_bytes=len(blob),wall_seconds=time.monotonic()-start,parent_cpu_seconds=time.process_time()-cpu,all_source_bytes_unchanged=True)
    raw=encode(verdict);(output/'VERIFICATION.json').write_bytes(raw);print(json.dumps({'certificate_sha256':sha(blob),'certificate_bytes':len(blob),'verification_sha256':sha(raw),'verification_bytes':len(raw),'status':verdict['status'],'wall_seconds':verdict['wall_seconds']}))


if __name__=='__main__':main()
