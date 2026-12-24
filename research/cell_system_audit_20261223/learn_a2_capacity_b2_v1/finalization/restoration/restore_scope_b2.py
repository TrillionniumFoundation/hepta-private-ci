#!/usr/bin/env python3
"""Root-approved exact restoration of two out-of-scope clippy edits only."""
import argparse,hashlib,json,os,pathlib,runpy,stat
HERE=pathlib.Path(__file__).resolve().parent
COMMON=pathlib.Path('/home/alex/work/cell-fcf2-learn-a2-capacity-b2-runners-20261223-v1/common_b2.py')
assert hashlib.sha256(COMMON.read_bytes()).hexdigest()=='12b8672f23d46ec48ae1eb5bc63ef5cd7ae09960cbaa1a44127662e4bf83376d'
C=runpy.run_path(str(COMMON))
R,E=C['ROOT'],C['EVIDENCE']
REVIEW=E/'SCOPE_RESTORATION_REVIEW_B2'
FIX_SHA='180ef7b90b48cbb38c48dcae6c09abdc2426e137f09f859aa578b14a9f7ac15a'
REVIEW_SHA='fa8657f78aa64d470e3270d655438d2dbfe085909324985226a7dca3cea50e1b'
def main():
 p=argparse.ArgumentParser();p.add_argument('--go-sha256',required=True);args=p.parse_args()
 C['runner_guard']();C['require_tools']()
 gpath=E/'ROOT_SCOPE_RESTORATION_AUTH_B2.json';graw=C['read'](gpath);go=json.loads(graw)
 C['require'](C['sha'](graw)==args.go_sha256 and go['status']=='GO'
              and go['stage']=='restore_two_baseline_files'
              and go['product_head']==C['HEAD'] and go['source_manifest_sha256']==C['SOURCE_SHA']
              and go['original_fix_result_sha256']==FIX_SHA
              and go['scope_review_sha256']==REVIEW_SHA
              and go['restoration_script_sha256']==C['sha'](C['read'](__file__)),
              'exact separately reviewed restoration authorization')
 review_raw=C['read'](REVIEW/'SCOPE_RESTORATION_REVIEW_B2.json')
 C['require'](C['sha'](review_raw)==REVIEW_SHA and C['sha'](C['read'](E/'FIX_RESULT_B2.json'))==FIX_SHA,
              'original fix failure and complete review bytes')
 review=json.loads(review_raw);names=C['candidates'](C['frozen']())
 paths=[row['path'] for row in review['paths']]
 C['require'](paths==['codex-rs/hepta-agentd/src/compaction_checkpoint_host.rs',
                      'codex-rs/hepta-agentd/src/objective_runtime.rs'],'only two frozen baseline paths')
 C['require'](C['git']('rev-parse','HEAD').decode().strip()==C['HEAD']
              and C['dirty']()=={**{name:'??' for name in names},**{name:' M' for name in paths}},
              'same exact checkout and original two-path drift')
 for name,expected in names.items():
  C['require'](C['identity'](C['read'](R/name))==expected,'unchanged tested candidate '+name)
 fixed=json.loads(C['read'](E/'FIX_RESULT_B2.json'))
 C['require'](fixed['original_command']['returncode']==0,'restore scope only after actual inner fix success')
 pending=[]
 for row in review['paths']:
  name=row['path'];before=C['read'](R/name);baseline=C['read'](REVIEW/'PARENT_555B'/name)
  C['require'](C['identity'](before)==row['post_fix']
               and before==C['read'](E/'POST_FIX_DIRTY_SOURCE_B2'/name)
               and C['identity'](baseline)==row['parent']
               and baseline==C['git']('show',C['HEAD']+':'+name),
               'actual post-fix and exact published baseline '+name)
  pending.append((name,baseline))
 C['save'](E/'ROOT_SCOPE_RESTORATION_BEGIN_B2.json',{'root_go':{'path':str(gpath),'bytes':len(graw),'sha256':C['sha'](graw)},'original_review':review,'candidate_files_unchanged':18,'attempt':1,'automatic_retry':False})
 for name,baseline in pending:
  path=R/name
  fd=os.open(path,os.O_WRONLY|os.O_NOFOLLOW)
  try:
   info=os.fstat(fd);C['require'](stat.S_ISREG(info.st_mode) and info.st_nlink==1,'independent existing source')
   with os.fdopen(fd,'wb',closefd=False) as out:
    out.write(baseline);out.truncate();out.flush();os.fsync(out.fileno())
  finally:os.close(fd)
 guards=C['guards']()
 for row in review['paths']:
  C['require'](C['identity'](C['read'](R/row['path']))==row['parent'],'exact after restoration')
 receipt={'schema':'hepta.research.a2.b2-scope-restoration.v1','status':'RESTORED_EXACT_PUBLISHED_BASELINE','product_head':C['HEAD'],'source_manifest_sha256':C['SOURCE_SHA'],'original_fix_result_sha256':FIX_SHA,'scope_review_sha256':REVIEW_SHA,'root_go':{'path':str(gpath),'bytes':len(graw),'sha256':C['sha'](graw)},'restored_paths':review['paths'],'source_after':guards,'tests_or_models_or_fix_retries':0,'candidate_files_unchanged':18}
 C['save'](E/'ROOT_SCOPE_RESTORATION_B2.json',receipt)
 print(json.dumps({'receipt':str(E/'ROOT_SCOPE_RESTORATION_B2.json'),**C['identity'](C['read'](E/'ROOT_SCOPE_RESTORATION_B2.json'))}),flush=True)
if __name__=='__main__':main()
