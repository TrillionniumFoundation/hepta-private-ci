import pathlib,json,hashlib,urllib.request,urllib.parse,os,time,traceback
assets=json.loads("[{\"name\":\"librusty_v8_ptrcomp_sandbox_release_x86_64-unknown-linux-gnu.a.gz\",\"bytes\":29366352,\"sha256\":\"a35c75d1f26e6a983885a45b33490a4ebe54f05050568b32b89cfb421b30b583\",\"url\":\"https://github.com/openai/codex/releases/download/rusty-v8-v150.4.0/librusty_v8_ptrcomp_sandbox_release_x86_64-unknown-linux-gnu.a.gz\"},{\"name\":\"rusty_v8_ptrcomp_sandbox_release_x86_64-unknown-linux-gnu.sha256\",\"bytes\":262,\"sha256\":\"6774b42c9424c098c72a805c08d4e94be17c591cf02b1dc2633060255a8a61be\",\"url\":\"https://github.com/openai/codex/releases/download/rusty-v8-v150.4.0/rusty_v8_ptrcomp_sandbox_release_x86_64-unknown-linux-gnu.sha256\"},{\"name\":\"src_binding_ptrcomp_sandbox_release_x86_64-unknown-linux-gnu.rs\",\"bytes\":39884,\"sha256\":\"7727826ae479bdb645e807239fb12d1f8e2e23de7a6cf16f5ee592690d1d8506\",\"url\":\"https://github.com/openai/codex/releases/download/rusty-v8-v150.4.0/src_binding_ptrcomp_sandbox_release_x86_64-unknown-linux-gnu.rs\"}]")
out=pathlib.Path('/home/alex/work/cell-fcf2-v8-default-sandbox-evidence-v1-20261223/official-artifacts-v2')
out.mkdir(exist_ok=False);os.umask(0o077)
class OfficialRedirect(urllib.request.HTTPRedirectHandler):
 def redirect_request(self,req,fp,code,msg,headers,newurl):
  u=urllib.parse.urlparse(newurl)
  if u.scheme!='https' or u.hostname not in ('github.com','release-assets.githubusercontent.com','objects.githubusercontent.com'):raise RuntimeError('unexpected official asset redirect host')
  return super().redirect_request(req,fp,code,msg,headers,newurl)
opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),OfficialRedirect())
rows=[];start=time.monotonic_ns()
with (out/'EXPECTED_OFFICIAL_ASSETS.json').open('x') as f:json.dump(assets,f,indent=2)
try:
 for entry in assets:
  partial=out/(entry['name']+'.partial');h=hashlib.sha256();size=0
  with partial.open('xb') as dst,opener.open(urllib.request.Request(entry['url'],headers={'Accept-Encoding':'identity','User-Agent':'Hepta-V8-scoped-validation/1.0'}),timeout=30) as response:
   assert response.status==200
   while True:
    data=response.read(65536)
    if not data:break
    size+=len(data);assert size<=entry['bytes'];h.update(data);dst.write(data)
    assert time.monotonic_ns()-start<150_000_000_000
   dst.flush();os.fsync(dst.fileno())
  assert size==entry['bytes'] and h.hexdigest()==entry['sha256']
  final=out/entry['name'];partial.rename(final)
  rows.append({**entry,'path':str(final),'actual_bytes':size,'actual_sha256':h.hexdigest()})
  with (out/('RECEIVED_'+str(len(rows))+'.json')).open('x') as f:json.dump(rows[-1],f,indent=2)
 checks=next(r for r in rows if r['name'].endswith('.sha256'))
 expected={}
 for line in pathlib.Path(checks['path']).read_text().splitlines():
  value,name=line.split(maxsplit=1);expected[name.lstrip('*')]=value
 assert len(expected)==2
 for row in rows:
  if not row['name'].endswith('.sha256'):assert expected[row['name']]==row['actual_sha256']
 result={'status':'VERIFIED_OFFICIAL_CI_ARTIFACT_PAIR','source_release':'https://github.com/openai/codex/releases/tag/rusty-v8-v150.4.0','release_id':361445880,'same_existing_repository_setup_action':'.github/actions/setup-rusty-v8/action.yml','profile':'ptrcomp_sandbox_release','assets':rows,'archive_and_binding_match_release_manifest':True,'cargo_runs':0,'elapsed_ns':time.monotonic_ns()-start}
except BaseException:
 result={'status':'FAILED','retained_completed_assets':rows,'error':traceback.format_exc(),'elapsed_ns':time.monotonic_ns()-start}
with (out/'RESULT.json').open('x') as f:json.dump(result,f,indent=2);f.write('\n')
print(json.dumps(result),flush=True)
raise SystemExit(0 if result['status']=='VERIFIED_OFFICIAL_CI_ARTIFACT_PAIR' else 1)
