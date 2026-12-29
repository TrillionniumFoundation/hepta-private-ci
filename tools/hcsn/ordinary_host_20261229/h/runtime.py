"""G plus an explicit, lifecycle-owned consumer. No added service or dependency."""
from pathlib import Path
from hashlib import sha256
import argparse
import sys
import json
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'g'))
import combined
import integrate
import candidate
import port
from port import A,W,once

def load(roots):
    src=candidate.load(roots)
    for name,oid in json.loads((HERE/'extra.json').read_bytes()).items():
        raw=(roots['main']/name).read_bytes()
        if port.blob(raw)!=oid or raw!=(roots['latest']/name).read_bytes():
            raise ValueError('input changed '+name)
        src['main'][name]=raw.decode()
    return src

def patch(roots):
    src=load(roots)
    body=combined.change(roots)
    p=A+'runtime.rs'
    raw=src['main'][p]
    old=raw[raw.index('pub async fn run('):raw.index('    let production_operations =')]
    raw=once(raw,old,(HERE/'agentd.rs').read_text())
    raw=once(raw,'    let shared_terminal_runtime = config.take_shared_terminal_runtime();','''    let shared_terminal_runtime = config.take_shared_terminal_runtime();
    if ordinary.is_some() && shared_terminal_runtime.is_none() {
        return Err(AgentdError::Invalid("ordinary host requires shared terminal learning".into()));
    }''')
    raw=once(raw,'''        .await?;
        Ok(())
    }
    .await;
    if let Err(error) = startup''','''        .await?;
        if let Some(consume) = ordinary {
            tasks.spawn_required("ordinary-native-turns", consume(cancellation.child_token()))?;
        }
        Ok(())
    }
    .await;
    if let Err(error) = startup''')
    body[p]=raw
    body[A+'lib.rs']=once(body[A+'lib.rs'],'pub use runtime::run;', '''pub use runtime::run;
pub use runtime::run_ordinary_agentd_v1;
pub use codex_arg0::Arg0DispatchPaths as AgentdArg0PathsV1;''')
    body[combined.ORD]=once(body[combined.ORD],'impl AgentdAdmittedTurnV1 {','''impl AgentdAdmittedTurnV1 {
    pub fn run_id(&self) -> &StableId {
        &self.exact.decision.episode_id
    }
''')
    p=W+'native_app_server.rs'
    body[p]=once(body[p],'pub use ordinary::{OrdinaryNativeConfigV1, OrdinaryNativeWorkerV1};','pub use ordinary::{OrdinaryNativeConfigV1, OrdinaryNativeWorkerV1, OrdinaryNativeReportV1};')
    p=W+'ordinary_native.rs'
    def edit(a,b):
        body[p]=once(body[p],a,b)
    edit('pub struct OrdinaryNativeWorkerV1 {','''pub struct OrdinaryNativeWorkerV1 {
    bound_provider: std::sync::Weak<AgentdOrdinaryProviderV1>,''')
    edit('        let provider: Arc<dyn AgentdIntelligenceInvocationProviderV1> = provider;', '''        let bound_provider = Arc::downgrade(&provider);
        let provider: Arc<dyn AgentdIntelligenceInvocationProviderV1> = provider;''')
    edit('Ok(Self { driver, config, runtime, turns })','Ok(Self { bound_provider, driver, config, runtime, turns })')
    edit('        let (expected_revision,context,envelope,prompt,decision,guard) = turn.into_local_turn(', '''        self.execute_turn(turn, control, cancellation).await
    }

    async fn execute_turn(
        &mut self,
        turn: AgentdAdmittedTurnV1,
        control: &mut DurableInferenceControl,
        cancellation: &CancellationToken,
    ) -> Result<NativeDurableLearningRunOutputV1> {
        let (expected_revision,context,envelope,prompt,decision,guard) = turn.into_local_turn(''')
    body[p]+=(HERE/'host.rs').read_text()
    return body

def delta(roots,after='g'):
    base=load(roots)['main']
    if after=='g':base=base|combined.change(roots)
    elif after!='main':raise ValueError('invalid stage')
    return port.render(base,{p:t for p,t in patch(roots).items() if base.get(p)!=t}).encode()

if __name__=='__main__':
    p=argparse.ArgumentParser()
    for k in [*port.REVISIONS,'latest']:p.add_argument(k,type=Path)
    p.add_argument('--diff',type=Path)
    p.add_argument('--after-g',type=Path)
    a=p.parse_args()
    roots={k:getattr(a,k) for k in [*port.REVISIONS,'latest']}
    for name,dest in [('main',a.diff),('g',a.after_g)]:
        b=delta(roots,name)
        if dest:
            with dest.open('xb') as f:f.write(b)
        print(name,len(b),sha256(b).hexdigest())
