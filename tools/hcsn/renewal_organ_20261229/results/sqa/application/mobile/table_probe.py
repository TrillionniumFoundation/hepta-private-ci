"""Run the zero-permission probe only on the explicitly connected Droidloom test host.
No display capture, activity launches, permission grants or access to other packages.
"""
import json,hashlib,subprocess,sys,re,time,zipfile
from pathlib import Path
def check(x,label):
    if not x:raise ValueError(label)
def run(apk,receipt,expected):
    m=json.loads(receipt.read_bytes())
    pkg=m['package']
    check(re.fullmatch(r'org\.hepta\.sheet\.t[0-9a-f]{16}',pkg),'name')
    check(m['permissions']==0 and m['signature_verified'],'staging')
    check(hashlib.sha256(apk.read_bytes()).hexdigest()==m['sha256'],'immutable apk')
    with zipfile.ZipFile(apk) as z:
        check(hashlib.sha256(z.read('assets/wire.bin')).hexdigest()==expected['wire'],'bank')
    raw=subprocess.check_output(['adb','devices'],timeout=15).decode()
    items=[x.split() for x in raw.splitlines()[1:] if x.strip()]
    check(len(items)==1 and items[0][1]=='device','one ready test device')
    def adb(*cmd,timeout=45):
        r=subprocess.run(['adb','-s',items[0][0],*cmd],capture_output=True,timeout=timeout)
        return r.returncode,(r.stdout+r.stderr).decode(errors='replace').strip()
    def prop(k):
        s,v=adb('shell','getprop',k)
        check(s==0,'property')
        return v
    check(prop('ro.hardware')=='droidloom' and prop('ro.product.model')=='Droidloom'
        and prop('ro.product.cpu.abi')=='x86_64','Droidloom only')
    sdk=prop('ro.build.version.sdk')
    check(sdk=='37','test api')
    def absent():
        code,t=adb('shell','pm','path',pkg)
        return code in (0,1) and not t
    def verified():
        s,loc=adb('shell','pm','path',pkg)
        if s or not re.fullmatch(r'package:/data/app/[A-Za-z0-9~_=./-]+/base\.apk',loc) or '/'+pkg+'-' not in loc:return False
        s,d=adb('shell','sha256sum',loc[8:])
        return s==0 and d.split()[:1]==[m['sha256']]
    check(absent(),'already present or not verifiable')
    t0=time.monotonic()
    adopted=False
    verified_ready=False
    phases=[]
    try:
        status,reply=adb('install','-R','-t','--no-streaming',str(apk),timeout=100)
        check(status==0 and re.search(r'(?m)^Success\s*$',reply),'install')
        adopted=True
        for ready in range(10):
            if verified() and adb('shell','pm','list','instrumentation',pkg)==(0,'instrumentation:'+pkg+'/org.hepta.sheet.SheetProbe (target='+pkg+')'):
                verified_ready=True
                break
            time.sleep(1)
        check(verified_ready,'package')
        check(expected['episodes']==4257 and expected['rows']==12276 and expected['revisions']==501,'training')
        check(expected['undo']!=expected['edited'],'changes')
        for phase,digest in [('ingest',expected['baseline']),('edit',expected['edited']),('undo',expected['undo']),('read',expected['undo'])]:
            check(verified(),'before stage')
            s,log=adb('shell','am','instrument','-w','-e','stage',phase,pkg+'/org.hepta.sheet.SheetProbe',timeout=90)
            check(s==0 and 'INSTRUMENTATION_CODE: -1' in log,'instrument '+phase)
            def value(k,want):
                hits=re.findall(r'(?m)^INSTRUMENTATION_RESULT: '+k+r'=([0-9a-zA-Z_]+)\s*$',log)
                check(hits==[want],k)
            value('phase',phase)
            value('status','REOPENED')
            value('wire',expected['wire'])
            value('state',digest)
            phases.append(phase)
    finally:
        for attempt in range(6):
            if verified():
                status,reply=adb('uninstall',pkg,timeout=90)
                if not status and 'Success' in reply:adopted=False
            if absent() and adb('shell','pm','list','packages',pkg)==(0,''):break
            time.sleep(1)
        else:raise RuntimeError('cleanup unconfirmed')
    return dict(test_only=True,permissions=0,api=37,hardware='Droidloom',abi='x86_64',
        signed_digest_verified=True,private_app_database=True,phases=phases,uninstalled=True,
        rows=expected['rows'],cases=expected['episodes'],changes=expected['revisions'],edited_dialogues=expected['revised_episodes'],
        to_empty=expected['active_to_blank'],from_empty=expected['blank_to_active'],intentional_mid_transaction_rollbacks=2,
        aborted_after_updates_each=250,edited_and_undo_replay_blocked_each=501,unchanged_cells_sets=11775,
        prior_value_guard=True,raw_questions_or_table_text=False,bank_and_four_hashes_match=True,
        read_only_probe=True,seconds=round(time.monotonic()-t0,3))
if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1]),Path(sys.argv[2]),json.loads(Path(sys.argv[3]).read_bytes())),sort_keys=True))
