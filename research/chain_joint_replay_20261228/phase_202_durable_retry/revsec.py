from replay import item,decode,sha,require,derive
import json,re

def second(original):
    r=item('reverse')
    [(h,z)]=re.findall(r'^seal (\S+) (\S+)$',r,re.M)
    p=decode(z)
    require(sha(p)==h,'second archive')
    d=json.loads(p)
    [first]=re.findall(r'^ATTEMPTS (\S+)$',item('query'),re.M)
    require(d['initial_sha256']==sha(decode(first)),'initial log pointer')
    require(d['disk']=='ext4 259:2'and d['exe_sha256']==original['supplement_binary'] and d['roster_sha256']==original['supplement_roster'],'same binary')
    require(list(d['logs'])==['1','0'],'reverse order')
    attempts=[]
    for k,row in d['logs'].items():
        log=row['log']
        require(sha(log.encode())==row['log_sha256'],'output digest')
        require(original['supplement_attempts'][int(k)]['argv']==row['argv'],'same selector')
        require('outcome '+k+' '+str(row['exit'])+' '+str(row['elapsed_ns'])+' '+row['log_sha256']in r,'outcome')
        require(row['exit'] in [0,101]and 'running 1 test'in log and row['argv'][0]in log,'test state')
        t='ok. 1 passed; 0 failed' if row['exit']==0 else 'FAILED. 0 passed; 1 failed'
        require('test result: '+t+'; 0 ignored; 0 measured; 1003 filtered out;'in log,'result')
        attempts.append({key:value for key,value in row.items() if key!='log'})
    probe,events=derive(d['logs']['0']['log'])
    return dict(attempts=attempts,probe=probe),events,[d['logs'][str(i)]['log']for i in [0,1]]
