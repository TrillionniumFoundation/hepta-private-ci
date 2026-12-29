"""Project the one archived build. Never runs Bazel or creates a package on the host."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET
import zlib

SHA = lambda data: hashlib.sha256(data).hexdigest()
PACK = 'cc7135c752481bece2f86f83a14b521b48b8681bab8b08875a45faa268027a8e'
RAW = '58af43c28481672102e7f5e81ca156bf6aa6526c7a91fff240bc2e8c3c653b39'
PREFIX = '074dea3403cf07fb72d182a4bd23c49e08406334a6363c7d538d59bc0e223703'
BUILD = 'f4959e60a4f464407f7cb130df13d48520161fb5f5edf027832385b6b3928c49'
TEST = 'c6ba0ecf3c2c74259b97983fb770c3b040f46a067353a9152310401d75cdaf43'
SEAL = 'd568982fe7644e83c994dd75436891b30df20340642cfe0213e9c40f8d353347'
OBS = {'s127chainlink':'d4d77753735208147efc3cf1690c3ca59742182a96366c131ff4cd23a860ab87',
       's128bazelecho':'f2c57896e0cf583c21113a7070a2791700cf243fa191d3251f700de79976ad47'}


def require(test,what):
    if not test:
        raise ValueError(what)


def one(pattern,s):
    found=re.findall(pattern,s,re.M)
    require(len(found)==1,'expected unique summary')
    return found[0]


def artifact(blob):
    require(SHA(blob['text'].encode())==blob['scrubbed'],'redacted artifact hash')
    return {k:blob[k] for k in ('bytes','sha256','scrubbed')}


def native(path,files,record):
    xml,log=files[path],files[path[:-3]+'log']
    suite=ET.fromstring(xml['text'])
    name=path[len('testlogs/'):-len('/test.xml')]
    require([x.tag for x in suite.iter()]==['testsuites','testsuite','testcase','system-out'],'JUnit shape')
    top,case=suite.find('.//testsuite'),suite.find('.//testcase')
    require(top.get('name')==case.get('name')==name and case.get('status')=='run','JUnit target')
    require(record==[{k:top.get(k) for k in ('tests','failures','errors')}]
            ==[{'tests':'1','failures':'0','errors':'0'}],'JUnit counts')
    txt=log['text']
    require(suite.find('.//system-out').text.strip().partition('\n')[2].strip()==txt.strip(),'XML != log')
    for blob in (xml,log):
        require(blob['scrubbed']==blob['sha256'] and len(blob['text'].encode())==blob['bytes'],'test bytes')
    headings=[int(n) for n in re.findall(r'^running (\d+) tests?$',txt,re.M)]
    result=one(r'^test result: ok\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out; finished in [\d.]+s$',txt)
    passed,failed,ignored,measured,filtered=map(int,result)
    entries=re.findall(r'^test (.+?) \.\.\. ok$',txt,re.M)
    require(len(entries)==len(set(entries))==passed==headings[0] and
            (failed,ignored,measured,filtered)==(0,0,0,0),'native accounting')
    return dict(xml=artifact(xml),log=artifact(log),status='run',xml_counts=[1,0,0],xml_stdout_match=True,
                headings=headings,passed=passed,failed=failed,ignored=ignored,measured=measured,
                filtered=filtered,unique_ok=len(set(entries)),
                sorted_names_sha256=SHA('\n'.join(sorted(entries)).encode()))


def details(blob):
    t=blob['text']
    analyzed=one(r'^INFO: Analyzed (\d+) targets \((\d+) packages loaded, (\d+) targets configured, (\d+) aspect applications\)\.$',t)
    processes=one(r'^INFO: (\d+) processes: (\d+) action cache hit, (\d+) internal, (\d+) processwrapper-sandbox\.$',t)
    actions=int(one(r'^INFO: Build completed successfully, (\d+) total actions$',t))
    require(int(processes[0])==actions and not re.search('^ERROR:',t,re.M),'Bazel footer')
    warnings=re.findall(r'^WARNING: (.+)$',t,re.M)
    kinds=['platforms','rules_cc','libgit2-sys','libssh2-sys']
    require(len(warnings)==4 and all(any(k in s for s in warnings) for k in kinds),'Bazel warning classes')
    n=sum(map(int,re.findall(r'^warning: (\d+) warnings? emitted$',t,re.M)))
    return dict(file=artifact(blob),analyzed=list(map(int,analyzed)),actions=actions,
                processes=list(map(int,processes)),warnings=kinds,rust_warnings_emitted=n,
                log_success_marker=True,original_outer_exit=None)


def project(package,original):
    require(len(package)==38704 and SHA(package)==PACK,'sealed transfer')
    raw=zlib.decompress(base64.b64decode(package,validate=True))
    require(len(raw)==225792 and SHA(raw)==RAW,'sealed receipt')
    d=json.loads(raw)
    files=d['files']
    require(d['exceptions']==[] and len(files)==20,'unverified material')
    build,test=files['resumed55.log'],files['resumed55test.log']
    require((build['sha256'],build['bytes'])==(BUILD,130530),'build log')
    require((test['sha256'],test['bytes'])==(TEST,4589) and SHA(original)==TEST and len(original)==4589
            and SHA(original[:2302])==PREFIX,'test prefix')
    require('INFO: Found 4 targets...' in build['text'],'rlib count')
    t=test['text']
    require('INFO: Found 6 targets and 14 test targets...' in t and
            one(r'^Executed (\d+) out of (\d+) tests: (\d+) tests pass and (\d+) were skipped\.$',t)==
            ('9','14','9','5'),'test footer')
    labels=re.findall(r'^//codex-rs/(hepta-[a-z-]+):([a-z_0-9-]+)\s+(SKIPPED|PASSED)(?: in [\d.]+s)?$',t,re.M)
    states={group+'/'+label:state for group,label,state in labels}
    require(len(labels)==len(states)==14,'Bazel targets')
    tests={}
    for path,summary in d['tests'].items():
        label=path[len('testlogs/codex-rs/'):-len('/test.xml')]
        require(states[label]=='PASSED','native target label')
        tests[label]=native(path,files,summary)
    return dict(schema='desktop128.1',tree=d['tree'],head=d['head'],entries=d['confirmed'],
                index_sha256=d['index_sha256'],exceptions=len(d['exceptions']),
                lock_files=d['sources'],observed=d['observed'],finished=d['finished'],
                seal_script_sha256=SEAL,transfer_sha256=PACK,
                receipt_sha256=RAW,prefix_bytes=2302,prefix_sha256=PREFIX,observations=OBS,
                libraries=d['lib'],build=details(build),test=details(test),targets=states,tests=tests)


def observations(p):
    require(SHA((p/'runs/desktop-s128old.py').read_bytes())==SEAL,'collector origin')
    for tag,digest in OBS.items():
        b=(p/'logs'/('desktop-'+tag+'-succeeded.json')).read_bytes()
        rec=json.loads(b)
        require(SHA(b)==digest and rec['state']=='succeeded' and rec['exit']==0,'earlier observation')
        if tag=='s127chainlink':
            require(BUILD in rec['output'] and PREFIX in rec['output'],'earlier prefix')
        else:
            require(TEST in rec['output'],'final test observation')


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--archive',type=Path)
    ap.add_argument('--test-log',type=Path)
    ap.add_argument('--stage96',type=Path)
    ap.add_argument('--stream',action='store_true')
    args=ap.parse_args()
    if args.stage96:
        observations(args.stage96)
    if args.stream:
        package,original=map(base64.b64decode,json.load(sys.stdin))
    else:
        require(args.archive and args.test_log,'two original files required')
        package,original=args.archive.read_bytes(),args.test_log.read_bytes()
    print(json.dumps(project(package,original),indent=2,sort_keys=True))
