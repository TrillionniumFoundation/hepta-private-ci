#!/usr/bin/env python3
"""Verify the frozen supply-chain evidence ZIP without host or service access."""
import argparse, hashlib, json, pathlib, zipfile

def require(value, message):
    if not value:
        raise ValueError(message)

def verify(path):
    with zipfile.ZipFile(path) as archive:
        names=archive.namelist()
        require(len(names)==len(set(names)), 'duplicate member')
        require(all(not n.startswith('/') and '..' not in pathlib.PurePosixPath(n).parts for n in names), 'unsafe member name')
        manifest=json.loads(archive.read('MANIFEST.json'))
        require({x['path'] for x in manifest['files']}==set(names)-{'MANIFEST.json'}, 'complete manifest')
        for row in manifest['files']:
            data=archive.read(row['path'])
            require(len(data)==row['bytes'], 'member length: '+row['path'])
            require(hashlib.sha256(data).hexdigest()==row['sha256'], 'member SHA: '+row['path'])
        phase1=json.loads(archive.read('PHASE1_CAPTURE.json'))
        status=[x['json'] for k,x in phase1['files'].items() if '/source-readiness/' in k][0]
        require(status['counts']=={'INPUT_UNAVAILABLE':24} and status['usable']==0, 'original observed status')
        require(len(status['probes'])==24 and all(x['status']=='INPUT_UNAVAILABLE' and x['input_failures']=={} for x in status['probes']), 'original probe evidence')
        require(status['latest_source_quote_ms']==1793768352990, 'source timestamp')
        phase4=json.loads(archive.read('PHASE4_CAPTURE_SANITIZED.json'))
        require(phase4['socket_nodes']['/run/user/1000/heptatrader/tools.sock']['exists'] is False, 'socket observation')
        require(phase4['capture_redaction']['raw_environment_stored_in_deliverables'] is False, 'declared environment redaction')
        for proc in phase4['process_endpoint_environment'].values():
            require(set(proc['selected'])=={'HOME','XDG_RUNTIME_DIR','PYTHONPATH'}, 'only requested environment fields')
        messages=[x['message'] for x in phase4['journal']['rows']]
        require(any('IB_FX_CASH_RESTART_CATCHUP_EXECUTION_INVALID' in x for x in messages), 'execution failure observed')
        require(any('TOOL_GATEWAY_EXECUTION_EVENT_READINESS_TIMEOUT:connect failed' in x for x in messages), 'gateway failure observed')
        feed=json.loads(archive.read('FEED_STATUS_READ_RECEIPT.json'))
        observations=[]
        for item in feed['files']:
            data=item['text'].encode()
            require(len(data)==item['size'] and hashlib.sha256(data).hexdigest()==item['sha256'], 'feed file pin')
            obj=json.loads(data)
            if 'data_health' in obj:
                obj=obj['data_health']
                obj=obj.get('collector_progress',obj)
            require(obj['counts']['QUOTE']==0, 'no successful quote in selected segment')
            require(obj['failure_reasons']=={'SOCKET_CONNECT_FAILED':obj['counts']['FAILURE']}, 'actual failure code counts')
            observations.append(obj['counts'])
        require(sorted(x['FAILURE'] for x in observations)==[50,362,362], 'three selected segment counts')
    return {'status':'FROZEN_EVIDENCE_INTEGRITY_PASS','manifest_members':len(manifest['files']),
            'live_query_performed':False,'model_calls':0,'training_calls':0,'service_mutations':0,
            'does_not_prove_recovery':True}

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('private_zip');args=parser.parse_args()
    print(json.dumps(verify(args.private_zip),indent=2))
