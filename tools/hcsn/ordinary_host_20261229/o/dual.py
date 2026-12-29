"""One immutable, pre-registered two-generation model contract and two real ObjectiveStart calls."""
from pathlib import Path
from hashlib import sha256
import sys,json,lzma,base64
from unittest.mock import patch
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'n'))
import start
from start import subs,rep,take,driver,port,update,KEYS
ACTOR='int02_ordinary_hia'
LIB='6e459b615ece4c0ed545641a92e0b3c047f1894804c2b70508808a0e56adcc48'
ASM='2516803bca81ee3c27740418f7f560679cdd2c6a844c45f69c43fdf6229a5d49'
def here(name):return (HERE/name).read_text()
def replace(text,k,v,n):
    assert text.count(k)==n,(k,text.count(k))
    return text.replace(k,v)

def rust(roots):
    t=start.rust(roots).decode()
    t=subs(t,('fn int02_ordinary_objective()',f'fn {ACTOR}()'),
        ('    pub endpoint: Option<crate::endpoint::Endpoint>,','''    pub endpoint: Option<crate::endpoint::Endpoint>,
    seen:Arc<std::sync::Mutex<crate::port::Seen>>,
    ingress:crate::record::Ingress,
    captured:Arc<AgentdObjectiveInputOwnerV1>,'''),
        ('let registration=crate::registered::register(&canonical,&identity.home_root,&prompt);','''let alternate=crate::fixture(1)?.0;
        let mut identity_bytes=b"fixture.hcsn.pair.v1\\0".to_vec();
        for input in [&prompt,&alternate] {
            identity_bytes.extend_from_slice(codex_hepta_types::Digest32::of_bytes(input.as_bytes()).as_array());
        }
        let plan=codex_hepta_types::Digest32::of_bytes(&identity_bytes);
        let mut registration=crate::registered::register(&canonical,&identity.home_root,&prompt,plan,0);
        let second=crate::registered::register(&canonical,&identity.home_root,&alternate,plan,1);
        assert_ne!(registration.registry,second.registry);
        assert_eq!(registration.tuple.digest(),second.tuple.digest());
        registration.registry=second.registry;'''),
        ('reg:registration,signing:', 'reg:registration,second,signing:'),
        ('maximum_records:1,','maximum_records:2,'),
        ('agent.clone().to_string(), 1).await?', 'agent.clone().to_string(), 2).await?'),
        ('client.objective_start(ingress.request).await','client.objective_start(ingress.request.clone()).await'),
        ('Ok(Self {root,identity,handle,signing,policy,original,ordinary','Ok(Self {root,identity,handle,signing,policy,original,seen,ingress,captured,ordinary'),
        ('    pub async fn records(',here('next.rs')+'    pub async fn records('),
        ('const ISSUER_ID: &str',here('second.rs')+'\nconst ISSUER_ID: &str'),
        ('(2u64<<30)','(8u64<<30)'),
        ('reg.binding.payload_digest.to_string().into();','reg.tuple.model_digest.to_string().into();'),
        ('pub fn register(base:&Path,home:&Path,prompt:&str)','pub fn register(base:&Path,home:&Path,prompt:&str,model_digest:Digest32,j:u8)'),
        ('let authority_root=base.join("prompt-authority");','let authority_root=base.join(format!("prompt-authority-{j}"));'),
        ('let item:serde_json::Value=serde_json::from_str(&prompt[5..]).unwrap();\n    let model_digest:Digest32=item["weights"].as_str().unwrap().parse().unwrap();','assert!(j<2);'),
        ('factor_id: id("factor:agentd-product"),','factor_id:id(&format!("factor:agentd-product:{j}")),'),
        ('content_digest: digest("factor:agentd-product"),','content_digest:Digest32::of_bytes(payload),'),
        ('grant_id: "grant:agentd-prompt-admission".to_owned(),','grant_id:format!("grant:agentd-prompt-admission:{j}"),'),
        ('grant_id: "grant:agentd-prompt-realization".to_owned(),','grant_id:format!("grant:agentd-prompt-realization:{j}"),'),
        ('nonce: [62; 32],','nonce:[62+2*j;32],'),
        ('nonce: [63; 32],','nonce:[63+2*j;32],'),
        ('realization_id: id("realization:agentd-product"),','realization_id:id(&format!("realization:agentd-product:{j}")),'),
        ('pub struct Seen {','pub struct Seen {\n    pub prior:Option<(Digest32,Digest32)>,'),
        ('    pub reg: Registration,','    pub reg: Registration,\n    pub second:Registration,'),
        ('assert_eq!(binding.run_id.as_str(),crate::record::RUN);','''assert_eq!(binding.run_id.as_str(),if self.seen.lock().unwrap().prior.is_none(){
            crate::record::RUN
        } else {crate::record::NEXT});'''),
        ('crate::product::prepare(material,record,&self.reg)','crate::product::prepare(material,record,reg)'),
        ('model_tuple:self.reg.tuple.clone()', 'model_tuple:reg.tuple.clone()'),
        ('expected_ledger_head:self.head','expected_ledger_head:head'),
        ('    for index in 0usize..1 {','    for index in 0usize..2 {'),
        ('        assert_eq!(host.records().await?.len(),1);','        assert_eq!(host.records().await?.len(),2*index+1);'),
        ('        assert_eq!(worker.lock().expect("worker lock").step(&ack)?, "ADVANCED");','''        assert_eq!(worker.lock().expect("worker lock").step(&ack)?, "ADVANCED");
        if index==0 { host.next(last.event_digest,last.chain_digest).await?; }'''),
        ('    assert_eq!(host.records().await?.len(),2);','    assert_eq!(host.records().await?.len(),4);'),
        ('/// One physical generation runs in a CPU-only worker.','/// Two physical generations run in one CPU-only worker.'),
        ('            .env("PYTHONPATH", python)','''            .env("HIA_LOCAL_ARTIFACT",std::env::var_os("HIA_LOCAL_ARTIFACT").ok_or("missing native artifact")?)
            .env("PYTHONPATH", python)'''))
    t=rep(t,'        assert_eq!(record.snapshot.run_id.as_str(),crate::record::RUN);','        let classified_items=',here('select.in'))
    t=subs(t,('        sequence: 1,\n        minimum_confidence:', '''        sequence: if record.snapshot.run_id.as_str()==crate::record::RUN {1} else {2},
        minimum_confidence:'''),
        ('        body_digest: digest("body"),','''        body_digest: {
            let request:codex_hepta_agent_protocol::AuthBusObjectiveBody=
                serde_json::from_slice(material.signed_payload()).unwrap();
            request.runtime_body_digest.parse().unwrap()
        },'''))
    return t.encode()

def worker(repo,assets,size):
    raw,ids=start.base_worker(repo,assets,size)
    t=subs(raw.decode(),('class Engine(PhysicalModel):',"EDIT_LIB="+repr(LIB)+'\n'+here('edit.in')+'\nclass Engine(PhysicalModel):'),
      ("        row=unpack('patch')","""        row=edit_natively(self.tensors['heads.PRED.weight'][0],self.tensors['heads.PRED.bias'][0],3)
        require(dig(row)==MATERIAL['patch_sha256'],'HIA exact bytes')
        self.applied=dig(row)"""),
      ("    with Path('numerical.json').open('xb')","""    facts.update(hia_sha=EDIT_LIB,applied=model.applied)
    with Path('numerical.json').open('xb')"""))
    compile(t,'worker','exec')
    return t.encode(),ids

def build(roots,repo,assets,size,library,so):
    assert sha256(so).hexdigest()==LIB and len(so)==13720
    pin=sha256((assets/'pred'/f'{size}.s3.f32').read_bytes()).hexdigest()
    assert sha256((repo/'tools/hcsn/owner_tick_20261228/edit.hepta').read_bytes()).hexdigest()==ASM
    with patch.object(driver,'rust',rust),patch.object(driver,'ACTOR',ACTOR),patch.object(driver.worker,'construct',worker):
        body,meta=driver.job(roots,repo,assets,size,library)
    additions=dict(hia=LIB,assembly=ASM,patch=pin)
    t=subs(body.decode(),('def prepare_runtime(work,env):',
        'ELF=lzma.decompress(base64.b85decode('+repr(base64.b85encode(lzma.compress(so)))+'))\n'+
        'def prepare_runtime(work,env):'),
        ('MODEL_META='+repr(meta),'MODEL_META='+repr(dict(meta,**additions))),
        ("'init_ms','events'","'init_ms','events','hia_sha','applied'"),
        ("    expected=json.loads(REFERENCE)['rows']","""    require(v['hia_sha']==MODEL_META['hia'] and v['applied']==MODEL_META['patch'],'native PRED')
    expected=json.loads(REFERENCE)['rows']"""),
        ("    with TemporaryDirectory(dir='/dev/shm',prefix='') as tmp:",
         "    with TemporaryDirectory(dir='/dev/shm',prefix='') as tmp, TemporaryDirectory(dir=cli.parent,prefix='hia-') as elfdir:"),
        ('            prepare_runtime(Path(tmp),env)','''            prepare_runtime(Path(tmp),env)
            require(hashlib.sha256(ELF).hexdigest()==MODEL_META['hia'],'ELF')
            lib=Path(elfdir)/'edit.so'
            with lib.open('xb') as f:f.write(ELF)
            env['HIA_LOCAL_ARTIFACT']=str(lib)'''),
        ('                    signals=[] if exact else','''                    hints=[] if exact else re.findall(r"Step[0-9]{1,3}N",text)[:35],
                    signals=[] if exact else'''),
        ("env.update(RUST_MIN_STACK=", "env.update(HEPTA_INTUITION_PROFILE='production',RUST_MIN_STACK="),
        ("'driver','replay'","""'driver','replay','not permitted','failed to map segment','FileNotFound','edit.so',
              'ordinary','admission','candidate','production','HIA','weight','artifact','binding',
              'integration','profile','factor','registry','generation','second','duplicate','already',
              'qualification','intuition','runtime','error','ack','panic','ledger','invalid','refused'"""),
        ("errors.append(item['message']['message'])","""msg=item['message']
                    spans=[str(k['line_start'])+':'+str(k['column_start']) for k in msg.get('spans',[]) if k['is_primary']]
                    errors.append(' '.join(spans)+' '+msg['message']+' '+str([k['message'] for k in msg.get('children',[])][:2]))"""))
    compile(t,'dual','exec')
    return t.encode(),dict(meta,**additions)

if __name__=='__main__':
    p=update.arguments()
    for k in ('repo','assets','so'):p.add_argument(k,type=Path)
    p.add_argument('size',choices=['0.1B','0.5B','1B'])
    for k in ('library','rust','job'):p.add_argument('--'+k,type=Path)
    a=p.parse_args()
    roots={k:getattr(a,k) for k in KEYS}
    if a.rust:
        with a.rust.open('xb') as out:out.write(rust(roots))
    source=a.library.read_text() if a.library else 'libs=[Path(os.environ["HCSN_NUMERIC_LIB"]).resolve(strict=True)]'
    raw,meta=build(roots,a.repo,a.assets,a.size,source,a.so.read_bytes())
    if a.job:
        with a.job.open('xb') as out:out.write(raw)
    print(json.dumps(dict(details=meta,job_sha256=sha256(raw).hexdigest(),bytes=len(raw)),sort_keys=True))
