from pathlib import Path,PurePosixPath
import hashlib,json,os,stat,subprocess,time,traceback,zipfile
os.umask(0o077)
ARCHIVE=Path('/home/qian-qi/ndu_r372_native_head_sources_282018_v1.private.zip')
WORK=Path('/home/qian-qi/ndu_r372_native_head_build_282018_v1')
EXPECTED={"source/THEOREM_ZH.md":{"bytes":11385,"sha256":"64d83f853e71e4be635d23e12e10607a9d55ea78280c31486f9c02ee19f2c53e"},"source/IMPLEMENTATION_ZH.md":{"bytes":5738,"sha256":"86fc4b7ce5a669b340f33797fef8ebc3b6b1b9bda0ae17168a2764570c9330a4"},"source/HEAD_MENU.json":{"bytes":4101,"sha256":"d585a67877db3642ca7966d644492d51049ffccac71da87b52146a5fb3ecf155"},"source/README.md":{"bytes":2422,"sha256":"77a5b0e4ee021cdb49fc685674d3dd8847dea0f775a88dde750fa4839485d7f3"},"source/COMMIT_PLAN.md":{"bytes":1053,"sha256":"bbff5ddc87a6cb13e3d6dad545872d269498d2d4a53709a755d3509166d0481a"},"source/UPSTREAM_PINS.json":{"bytes":392,"sha256":"4f0eacedb9ea1238e45d221d7de93391ab4311a4509064034c1dd375cff4e920"},"source/head_math.py":{"bytes":6224,"sha256":"da2963466911f8050248b26fd79d51be5aeb54f71a0cc8fbff72d40fc5265e85"},"source/head_contract.py":{"bytes":5336,"sha256":"edb35a47dbe1123df6fc606404d187152ad64eb4bf8932b6a75417feb1bf23fc"},"source/head_certificate.py":{"bytes":6742,"sha256":"4e1adc6c4f9530fc6e20baf77cde5fca01da25780aa1718e1d71213157c6f117"},"source/head_negatives.py":{"bytes":2999,"sha256":"12b84f19787c00416288a81e8b3c74e1e388114aa2cd2340b2143174a03cd72a"},"source/capture.rs":{"bytes":4294,"sha256":"7ca3708252675605cde915aaafbf8e3f40b42ab6db64da697c651d5ff72555c4"},"source/run_head.py":{"bytes":19272,"sha256":"c556978ae181826a2c6b23329d215d9a38d164499e941492099c908489e1ec05"},"source/hcsn_qvi.rs":{"bytes":18313,"sha256":"dd67a32894130ac8ea3eac4e6252ba662015fcd0bce209b972b763ed056fed28"},"source/OWNER_V2_ADDENDUM_ZH.md":{"bytes":2456,"sha256":"d193850d76d70d8d76ac7a569987db760928d9d892acc18203d19165434d14c8"},"source/OWNER_V21_ADDENDUM_ZH.md":{"bytes":2682,"sha256":"005c59e5c8d7452038f31cb5285b788c41a2e59a668fca4defd7a75911b702a6"},"source/SOURCE_PINS.json":{"bytes":2116,"sha256":"c1542381e12a33d57269227eb1c228d3f7b05c9d28340a1869101443f4e4c218"},"fixtures/trained_raw.hcsnq":{"bytes":1526,"sha256":"143327a76405958b17ccf3ea6f7c3db50b5f4f9efca4c7f339104562a7b39299"},"fixtures/development_inputs.bin":{"bytes":240715,"sha256":"ea7433fb6da645255eabed3b2ef3540fdb44fcc0e01ddad47335bb6cbd8430d6"},"fixtures/holdout16.golden":{"bytes":116400,"sha256":"e6d801736a500968ce56614589357055295d47011ea5cc9ec6c7beed1f13fb86"}}
INPUT_PIN={"bytes":176124,"sha256":"1beb02d27161112335fbe31b15a552b6ca775d821abb62b7f0b543a7fdc06752"}
RUSTC=Path('/home/qian-qi/.rustup/toolchains/stable-x86_64-unknown-linux-gnu/bin/rustc')
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def write(p,b):
 with p.open('xb') as f:
  if f.write(b)!=len(b):raise OSError('short write')
  f.flush();os.fsync(f.fileno())
 if p.read_bytes()!=b:raise OSError('readback '+p.name)
def dump(p,j):write(p,(json.dumps(j,sort_keys=True,indent=2)+'\n').encode())
def raw_file(p,limit):
 st=p.lstat()
 if not stat.S_ISREG(st.st_mode) or st.st_nlink!=1 or st.st_size>limit:raise ValueError('regular single-link bounded file '+str(p))
 return p.read_bytes()
WORK.mkdir(mode=0o700)
rec={'schema':'hepta.native_head.external-static-build.v1','compiler_started':False,'compiler_returncode':None,'candidate_executions':0,'model_forward_calls':0,'source_before':{},'source_after':{},'errors':[]}
start=time.monotonic()
try:
 raw=raw_file(ARCHIVE,1048576)
 if pin(raw)!=INPUT_PIN:raise ValueError('archive identity')
 with zipfile.ZipFile(ARCHIVE) as z:
  if sorted(z.namelist())!=sorted(EXPECTED) or len(z.infolist())!=len(EXPECTED):raise ValueError('exact members')
  for info in z.infolist():
   rel=PurePosixPath(info.filename)
   if rel.is_absolute() or '..' in rel.parts or '\\' in info.filename or not stat.S_ISREG(info.external_attr>>16):raise ValueError('member path/type')
   if info.file_size!=EXPECTED[info.filename]['bytes']:raise ValueError('member size')
   b=z.read(info)
   if pin(b)!=EXPECTED[info.filename]:raise ValueError('member identity')
   p=WORK.joinpath(*rel.parts);p.parent.mkdir(mode=0o700,parents=True,exist_ok=True);write(p,b)
 rec['source_before']={n:pin(raw_file(WORK/n,1048576)) for n in EXPECTED}
 compiler_before=pin(raw_file(RUSTC,64*1024*1024));rec['compiler_path']=str(RUSTC);rec['compiler_before']=compiler_before
 v=subprocess.run([str(RUSTC),'-Vv'],capture_output=True,timeout=20,check=False)
 rec['compiler_version']={'returncode':v.returncode,'stdout':v.stdout.decode(),'stderr':v.stderr.decode()}
 if v.returncode:raise ValueError('compiler version')
 command=[str(RUSTC),'--edition=2021','-O','-C','target-feature=+crt-static',str(WORK/'source/capture.rs'),'-o',str(WORK/'head_capture')]
 rec['argv']=command
 dump(WORK/'BUILD_PRE_EXECUTION.json',rec)
 with (WORK/'BUILD.stdout').open('xb') as stdout,(WORK/'BUILD.stderr').open('xb') as stderr:
  rec['compiler_started']=True
  run=subprocess.run(command,cwd=WORK,stdout=stdout,stderr=stderr,timeout=120,check=False)
  rec['compiler_returncode']=run.returncode
 if run.returncode:raise RuntimeError('compiler failed; no retry')
 binary=raw_file(WORK/'head_capture',16*1024*1024)
 if binary[:5]!=b'\x7fELF\x02':raise ValueError('ELF64 output')
 rd=subprocess.run(['/usr/bin/readelf','-lW',str(WORK/'head_capture')],capture_output=True,timeout=20,check=False)
 rec['readelf']={'returncode':rd.returncode,'stdout':rd.stdout.decode(),'stderr':rd.stderr.decode()}
 if rd.returncode or b'INTERP' in rd.stdout:raise ValueError('static ELF required')
 rec['binary_pin']=pin(binary);rec['statically_linked_no_interpreter']=True
except BaseException as e:
 rec['errors'].append({'stage':'build','type':type(e).__name__,'message':str(e),'traceback':traceback.format_exc()})
finally:
 try:
  rec['source_after']={n:pin(raw_file(WORK/n,1048576)) for n in EXPECTED}
  rec['source_unchanged']=rec['source_before']==rec['source_after']==EXPECTED
  rec['compiler_after']=pin(raw_file(RUSTC,64*1024*1024))
  if not rec['source_unchanged'] or rec.get('compiler_before')!=rec['compiler_after']:raise ValueError('final identities')
 except BaseException as e:rec['errors'].append({'stage':'final_identity','type':type(e).__name__,'message':str(e)})
 rec['logs']={}
 for n in ('BUILD.stdout','BUILD.stderr'):
  try:rec['logs'][n]={'pin':pin(raw_file(WORK/n,1048576)),'text':(WORK/n).read_text()}
  except BaseException as e:rec['logs'][n]={'read_error':str(e)}
 rec['elapsed_seconds']=time.monotonic()-start
 rec['passed']=rec['compiler_returncode']==0 and not rec['errors']
 try:dump(WORK/'BUILD_RECEIPT.json',rec)
 except BaseException as e:
  print(json.dumps({'status':'BUILD_RECEIPT_FAILED','original':rec,'final_error':str(e)}),flush=True)
  raise
if not rec['passed']:
 print(json.dumps({'status':'BUILD_FAILED','receipt':pin((WORK/'BUILD_RECEIPT.json').read_bytes()),'errors':rec['errors']}),flush=True)
 raise SystemExit(1)
members=dict(EXPECTED)
for n in ('head_capture','BUILD_RECEIPT.json'):members[n]=pin((WORK/n).read_bytes())
archive=WORK/'native_head_v21_inputs.private.zip'
with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
 for n,ex in sorted(members.items()):
  b=(WORK/n).read_bytes()
  if pin(b)!=ex:raise ValueError('pack member drift '+n)
  info=zipfile.ZipInfo(n,(2020,1,1,0,0,0));info.create_system=3;info.external_attr=(stat.S_IFREG|(0o700 if n=='head_capture' else 0o600))<<16;info.compress_type=zipfile.ZIP_DEFLATED;z.writestr(info,b)
with zipfile.ZipFile(archive) as z:
 if sorted(z.namelist())!=sorted(members):raise ValueError('final archive set')
 for n,ex in members.items():
  if pin(z.read(n))!=ex:raise ValueError('final archive member '+n)
summary={'status':'STATIC_BUILD_COMPLETE_NO_NATIVE_EXECUTION','work':str(WORK),'archive_path':str(archive),'archive_pin':pin(archive.read_bytes()),'members':members,'receipt_pin':pin((WORK/'BUILD_RECEIPT.json').read_bytes()),'native_model_calls':0,'compiler_returncode':0}
dump(WORK/'BUILD_PACKAGE.json',summary)
print(json.dumps(summary,sort_keys=True),flush=True)
