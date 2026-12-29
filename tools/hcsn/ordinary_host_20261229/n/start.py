"""Test-only ordinary ObjectiveStart with one physical response. No manual admission."""
import sys,json,re
from pathlib import Path
from unittest.mock import patch
from hashlib import sha256
from modules import assemble,take,rep,subs,READ
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'m'))
import driver
from driver import KEYS,port,update
base_rust=driver.rust
base_worker=driver.worker.construct
ACTOR='int02_ordinary_objective'

def rust(roots):
    text=base_rust(roots).decode()
    text=rep(text,'#[path = "../src/native_terminal_owners_test_support.rs"]','/// Both model generations',
             assemble(roots,port.blob)+'\n')
    text=rep(text,'    pub intelligence: NativeIntelligenceRunBinding,','    runtime: tokio::task::JoinHandle', '''
    pub ordinary: OrdinaryNativeWorkerV1,
    pub observer: Arc<Observer>,
    pub endpoint: Option<crate::endpoint::Endpoint>,
''')
    text=rep(text,'        let now = owners::now_ms()?;', '        let source_id = AgentId::parse',READ('initialize.in'))
    text=rep(text,'        let config = config\n            .with_intuition_policy_host','        let executable =',READ('compose.in'))
    text=rep(text,'        let (authorizer, issuer) =\n            effect::start(&canonical.join("effect"), agent.clone().to_string(), 2)',
             '    pub async fn records(',READ('submit.in'))
    text=rep(text,'async fn admit(\n','async fn seed_replay(','')
    text=rep(text,'        let mut request = host.request();','        assert!(result.output.succeeded());','''
        let episode=host.original.decision.episode_id.clone();
        let request_id=episode.to_string();
        let observer=Arc::clone(&host.observer);
        let endpoint=host.endpoint.take().expect("ordinary endpoint");
        let client=endpoint.client(host.signing.principals[1].principal_id.clone())?;
        let learning=NativeDurableTerminalLearningV1::new(
            host.handle.clone(),host.policy.clone(),host.original.clone(),
            client,Duration::from_secs(5),
        )?;
        let (result, trace)=tokio::time::timeout(Duration::from_secs(30),
            host.ordinary.run_next_detailed(&mut control,&CancellationToken::new())).await??;
''')
    text=subs(text,('original,ordinary,observer,endpoint,runtime,issuer','original,ordinary,observer,endpoint:Some(endpoint),runtime,issuer'),
              ('            learning,\n            owners::artifact_owner','            Arc::clone(&learning),\n            owners::artifact_owner'),
              ('fn int02_hcsn_generations()',f'fn {ACTOR}()'),
              ('        if index == 1 { host.admit_next().await?; }','        assert_eq!(host.records().await?.len(),1);'),
              ('    for index in 0usize..2 {','    for index in 0usize..1 {'),
              ('Numerical { episode: codex_hepta_types::StableId, prompt: String, reference: String }',
               'Numerical { episode: codex_hepta_types::StableId, seen: Arc<Mutex<crate::port::Seen>>, reference: String }'),
              ('ObserverMode::Numerical { episode, prompt, reference }',
               'ObserverMode::Numerical { episode, seen, reference }'),
              ('binding.decision_support_digest != Digest32::of_bytes(prompt.as_bytes())',
               'Some(binding.decision_support_digest) != seen.lock().unwrap().decision.as_ref().map(|d| d.decision.support_digest)'),
              ('    host.shutdown().await;', '''    let cancellation=CancellationToken::new();
    assert!(tokio::time::timeout(Duration::from_millis(100),
        host.ordinary.run_next_detailed(&mut control,&cancellation)).await.is_err());
    assert_eq!(host.records().await?.len(),2);
    host.shutdown().await;'''),
              ('/// Both model generations run in the same CPU-only worker.',
               '/// One physical generation runs in a CPU-only worker.'))
    for part in ('async fn admit(','.admit_next(', 'AgentRunSnapshot {', '.attach_context(', '::Decision {',
                 '.run_intelligence_with_durable_learning_detailed(','.run_start(', '::ContextAttached'):
        assert part not in text,part
    for i,k in enumerate(('let registration=crate::registered::register','let (config,ingress)=',
         'let (writer,trust,signing)=','let ordinary=OrdinaryNativeWorkerV1::bind','let mut runtime = tokio',
         'let before_records = handle.call','let outcome=client.objective_start','let mut seen=self.seen.lock().unwrap();\n        assert_eq!(seen.opens', 
         'let (request,inputs)=crate::product::prepare','let scoring=ScoringCommitmentV2','let intuition_product=Some',
         'assert!(remaining_micros>0);','let decision=prepared.production_decision','let actual=captured.get',
         'let (result, trace)=tokio::time::timeout','assert!(result.output.succeeded());','let history = learning.reconcile_capture')):
        text=subs(text,(k,f'eprintln!("Step{i}N"); '+k))
    return text.encode()

def worker(repo,assets,size):
    assert size=='0.1B'
    code,ids=base_worker(repo,assets,size)
    code=subs(code.decode(),('for g in [1,2]:','for g in [1]:'),
               ('exactly two events','exactly one event'))
    compile(code,'one','exec')
    return code.encode(),ids

def build(roots,repo,assets,library):
    with patch.object(driver,'rust',rust),patch.object(driver,'ACTOR',ACTOR),patch.object(driver.worker,'construct',worker):
        body,m=driver.job(roots,repo,assets,'0.1B',library)
    t=body.decode()
    t=subs(t,("require(len(v['events'])==2","require(len(v['events'])==1"),
           ('errors.append(item[\'message\'][\'message\'])','''msg=item['message']
                    spans=[str(k['line_start'])+':'+str(k['column_start']) for k in msg.get('spans',[]) if k['is_primary']]
                    errors.append(' '.join(spans)+' '+msg['message']+' '+str([k['message'] for k in msg.get('children',[])][:2]))'''),
           ("'driver','replay'", """'ordinary','admission','checkpoint','input','compiled','disposition',
                'qualification','tuple','consumed','canonical','binding','replay','registry','snapshot',
                'prompt','budget','authbus','final','factor','material','conditions','policy','host',
                'service','trigger','inference','path','activation','owner','expected','frontier',
                'already','incomplete','production','port','intuition','profile','signature','format',
                'evaluation','objective','trust','abstain','admitted','register','time','candidate',
                'authority','observer','ledger','digest','model','signed','credential','turn',
                'driver','replay'"""),
           ('                    signals=[] if exact else','''                    hints=[] if exact else re.findall(r"Step[0-9]{1,3}N",text)[:35],
                    signals=[] if exact else'''.replace('{{','{').replace('}}','}')),
           ("env.update(RUST_MIN_STACK=", "env.update(HEPTA_INTUITION_PROFILE='production',RUST_MIN_STACK="))
    compile(t,'ordinary','exec')
    return t.encode(),m

if __name__=='__main__':
    p=update.arguments()
    p.add_argument('repo',type=Path)
    p.add_argument('assets',type=Path)
    p.add_argument('--library',type=Path)
    p.add_argument('--rust',type=Path)
    p.add_argument('--job',type=Path)
    a=p.parse_args()
    roots={k:getattr(a,k) for k in KEYS}
    if a.rust:
        with a.rust.open('xb') as out:out.write(rust(roots))
    source=a.library.read_text() if a.library else 'libs=[Path(os.environ["HCSN_NUMERIC_LIB"]).resolve(strict=True)]'
    raw,meta=build(roots,a.repo,a.assets,source)
    if a.job:
        with a.job.open('xb') as out:out.write(raw)
    print(json.dumps(dict(details=meta,job_sha256=sha256(raw).hexdigest(),bytes=len(raw)),sort_keys=True))
