from verify import item,sha,require
import re
import json
import zlib
import base64

def backtrace(document):
    output=item('retry')
    [(digest,blob)]=re.findall(r'^backtrace_seal (\S+) (\S+)$',output,re.M)
    raw=zlib.decompress(base64.b64decode(blob,validate=True))
    require(sha(raw)==digest,'backtrace archive')
    d=json.loads(raw)
    require(d['original_sha256']==document['sha'],'original attempt record')
    rows=[json.loads(v)for v in document['attempts'].splitlines()]
    ids=[i for i,r in enumerate(rows)if r['rc']==101 and r['argv'][0].startswith('cell::discovery::directory::')]
    require([v['index']for v in d['attempts']]==ids and len(ids)==len(d['logs']),'retry set')
    for current in d['attempts']:
        i=current['index']
        row=rows[i]
        require(current['argv']==row['argv']and current['binary_sha256']==row['sha256'],'same selectors and binary')
        require(current['disk']=='ext4 259:2' and current['file']==row['file'],'placement')
        log=d['logs'][row['file']]
        require(sha(log.encode())==current['redacted_sha256'],'retry output')
        require(current['redacted_sha256']==current['sha256']or '<HOME>/'in log,'path masking')
        require('backtrace '+str(i)+' '+str(current['exit'])+' '+str(current['elapsed_ns'])+' '+current['sha256']in output,'retry receipt')
        require('running 1 test' in log and row['argv'][0] in log,'retry ran')
        require(current['exit']in (0,101),'retry result')
        result='ok. 1 passed; 0 failed'if current['exit']==0 else 'FAILED. 0 passed; 1 failed'
        require('test result: '+result+'; 0 ignored; 0 measured; 1002 filtered out;'in log,'verification')
    require([row['exit']for row in d['attempts']]==[101,0,0],'retry results')
    failed=d['logs']['client-test-5.log']
    require('discovery absolute deadline'in failed and '::assert_retry_preserves_sequence'in failed and '::sqlite_contention'in failed,'retry phase')
    return d
