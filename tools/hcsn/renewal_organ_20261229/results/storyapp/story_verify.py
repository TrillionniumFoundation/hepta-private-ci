"""Reconstruct the Java edit-search trace from Python's sealed trial table and verify the chain."""
import hashlib,json,struct,sys
from pathlib import Path
def require(ok):
    if not ok:raise ValueError('cross-platform receipt')
def run(base):
    def get(name):return json.loads((base/name).read_bytes())
    def sha(name):return hashlib.sha256((base/name).read_bytes()).hexdigest()
    bank=get('packet.json')
    java=get('jvm.json')
    ods=get('calc.json')
    apk=get('build.json')
    d=get('droid.json')
    self_edit=get('story_self.json')
    capture=get('story_seal.json')
    for n,h in apk['sources'].items():require(sha(n)==h)
    require(java['driver']==sha('story_desktop.py') and java['source']==sha('Story.java'))
    require(ods['program']==sha('story_calc.py') and d['program']==sha('story_probe.py'))
    require(bank['program']==sha('story_packet.py') and bank['source']==capture['input'])
    require(bank['seed']==self_edit['seed']==self_edit['rollback'])
    require(bank['input']==java['input'] and ods['input']==java['table'])
    require(apk['sha256']==d['apk'] and apk['signature_verified'] and not apk['permissions'])
    require(d['sqlite_reopened'] and d['verified_on_device'] and d['uninstalled'] and d['rollback'] and d['zero_permissions'])
    require(d['rows']==bank['n']==java['rows']==ods['opened']==20000 and ods['compared']==180000)
    require(ods['changed']==java['fields']['changed']==446 and not ods['rollback_mismatches'])
    require(java['heads']==d['heads']==[capture['outputs'][n]for n in java['arms']])
    require(java['arms']==['seed','visit','main','greedy','early','seed'])
    require(java['report']==d['report'] and java['fields']['routes']==1000 and java['fields']['steps']==2000)
    bits=dict(past=1,follow=2,relation=4,inherit=8)
    trial={sum(bits[k]for k in z['block']):z for z in self_edit['search']}
    h=hashlib.sha256()
    for i in range(4096):h.update(struct.pack('<H',i))
    h.update(bytes(8192))
    for i in range(16):
        x=trial[i];h.update(struct.pack('<HHH',i,x['energy'],x['anchor_changes']))
    require(h.hexdigest()==java['trace']==d['trace'])
    require(trial[java['fields']['winner']]==self_edit['winner'] and trial[java['fields']['greedy']]==self_edit['greedy_final'])
    return dict(trials=len(trial),codes=4096,trace=h.hexdigest(),prior=bank['seed'],child=self_edit['winner']['sha'],
        outputs=java['heads'],decisions_per_platform=120000,reopened_checks=d['rows'],
        additional_events=d['events_with_replay']-java['fields']['events'],program=sha('story_verify.py'))
if __name__=='__main__':print(json.dumps(run(Path(sys.argv[1])),indent=1,sort_keys=True))
