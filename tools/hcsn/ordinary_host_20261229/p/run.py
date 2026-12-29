"""Reopen an acknowledged O ledger for independent fixture allocator tests."""
from pathlib import Path
from hashlib import sha256
from unittest.mock import patch
import sys,json
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'o'))
import dual
from dual import subs,update,KEYS

ACTOR='int02_hia_credit'
original=dual.rust
def rust(roots):
    with patch.object(dual,'ACTOR',ACTOR):t=original(roots).decode()
    t=subs(t,
        ('Two public fixture roles, one isolated process.', 'Four public fixture roles. Closed ledger inspection in a fresh process.'),
        ('keys: [SigningKey; 3],','keys: [SigningKey; 4],'),
        ('SigningKey::from_bytes(&[33; 32]),','SigningKey::from_bytes(&[33; 32]),\n        SigningKey::from_bytes(&[44; 32]),'),
        ('let names = ["generator", "observer", "evaluator"];','let names = ["generator","observer","evaluator","allocator"];'),
        ('        LearningEvidenceRoleV1::Evaluator,\n    ];','        LearningEvidenceRoleV1::Evaluator,\n        LearningEvidenceRoleV1::CreditAllocator,\n    ];'),
        ('LearningEvidenceRoleV1::Evaluator => 2,','LearningEvidenceRoleV1::Evaluator => 2,\n            LearningEvidenceRoleV1::CreditAllocator => 3,'),
        ('LedgerWriter, ActivatedLearningTrustV1, Signing)>','LedgerWriter, ActivatedLearningTrustV1, Signing, ActivatedLearningTrustV1)>'),
        ('let second_copy=distribution.clone();','let second_copy=distribution.clone();\n    let archive=activate_learning_trust(&root,distribution.clone(),None,now)?;'),
        ('            keys,\n        },\n    ))','            keys,\n        },archive,\n    ))'),
        ('let (writer,trust,signing)=owners::learning','let (writer,trust,signing,archive)=owners::learning'),
        ('pub(super) struct DriverHost {','''pub(super) struct DriverHost {
    archive:codex_hepta_learning_ledger::ActivatedLearningTrustV1,
    release:std::sync::Weak<IntuitionPolicyLearningSink>,'''),
        ('let learning=Arc::new(IntuitionPolicyLearningSink::new(writer));','''let learning=Arc::new(IntuitionPolicyLearningSink::new(writer));
        let release=Arc::downgrade(&learning);'''),
        ('Ok(Self {root,identity,handle,signing,','Ok(Self {root,identity,handle,signing,archive,release,'),
        ('    pub async fn shutdown(self) {','''    pub async fn shutdown(self,actual:crate::credit::Actual)->TestResult<()> {
        let expected=self.records().await?;
        eprintln!("Step30N");'''),
        ('        let _ = self.issuer.await;','''        let _ = self.issuer.await;
        drop(self.ordinary);
        drop(self.handle);
        tokio::time::timeout(Duration::from_secs(5),async{
            while self.release.upgrade().is_some() {
                tokio::time::sleep(Duration::from_millis(10)).await;
            }
        }).await?;
        crate::credit::exercise(&self.root.path().join("learning"),self.archive,&self.signing,expected,actual)'''),
        ('    for index in 0usize..2 {','    let mut actual=Vec::new();\n    for index in 0usize..2 {'),
        ('        assert_eq!(join.run_id, episode);','''        assert_eq!(join.run_id, episode);
        assert_eq!(join.output_digest,codex_hepta_types::Digest32::of_bytes(result.output.output.as_bytes()));
        let observed:serde_json::Value=serde_json::from_str(&result.output.output)?;
        let scheduled:serde_json::Value=serde_json::from_str(&prompt[5..])?;
        assert_eq!(observed["weights"],scheduled["weights"]);
        assert_eq!(observed["generation"].as_u64(),Some(1+index as u64));
        actual.push((join.output_digest,observed["weights"].as_str().ok_or("missing weights")?.parse()?));'''),
        ('    host.shutdown().await;','''    drop(control);
    drop(server);
    drop(worker);
    host.shutdown(actual).await?;'''))
    return (t+'\n'+(HERE/'credit.rs').read_text()).encode()

def build(roots,repo,assets,size,library,so):
    with patch.object(dual,'ACTOR',ACTOR),patch.object(dual,'rust',rust):
        raw,meta=dual.build(roots,repo,assets,size,library,so)
    t=subs(raw.decode(),('def collect(work,rc):',(HERE/'collect.in').read_text()+'\ndef collect(work,rc):'),
        ('            numerical=collect(Path(tmp),proc.returncode)','''            numerical=collect(Path(tmp),proc.returncode)
            cold=collect_credit(Path(tmp),proc.returncode)'''),
        ('return dict(numerical=numerical,','return dict(cold=cold,numerical=numerical,'))
    compile(t,'job','exec')
    return t.encode(),meta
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
