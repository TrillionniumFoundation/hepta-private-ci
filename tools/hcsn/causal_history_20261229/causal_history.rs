//! Run in hepta-learning-artifacts/tests with history.hex. No live service.
use codex_hepta_learning_artifacts as art;
use art::LearningIterationCoordinatorV1 as Coordinator;
use art::LearningIterationObservationV1 as Obs;
use art::LearningEvaluationDispositionV1 as Evaluation;
use codex_hepta_types::{Digest32, Generation, StableId};

fn id(s:&str)->StableId {StableId::new(s).expect("fixture id")}
fn digest(raw:&[u8])->Digest32 {Digest32::of_bytes(raw)}
fn d(s:&str)->Digest32 {digest(s.as_bytes())}
struct Rows<'a>(&'a [u8]);
impl<'a> Rows<'a> {
    fn take(&mut self, n:usize)->&'a [u8] {
        let (x, rest)=self.0.split_at(n);
        self.0=rest;
        x
    }
    fn byte(&mut self)->usize {self.take(1)[0] as usize}
    fn two(&mut self)->usize {u16::from_be_bytes(self.take(2).try_into().unwrap()) as usize}
    fn pin(&mut self)->Digest32 {
        let text=self.take(32).iter().map(|c|format!("{c:02x}")).collect::<String>();
        let pin:Digest32=text.parse().expect("digest");
        assert!(!pin.is_zero());
        pin
    }
    fn prob(&mut self)->f64 {
        let x=f32::from_be_bytes(self.take(4).try_into().unwrap()) as f64;
        assert!((0.0..=1.0).contains(&x));
        x
    }
}

#[derive(Default)]
struct Evidence {
    brier:[f64;2], missed:[usize;2], fp:[usize;2], added:Vec<usize>, saved:usize,
}
impl Evidence {
    fn verdict(&self)->Evaluation {
        if self.brier[1] < self.brier[0] && self.added.is_empty() && self.missed[1]<=self.missed[0] {
            Evaluation::Qualified
        } else {Evaluation::NoUpdate}
    }
}
fn evaluate(data:&mut Rows<'_>,kind:usize,groups:usize,spans:&[(usize,usize)],labels:&[u8])
            ->Evidence {
    let mut e=Evidence::default();
    let mut loss=vec![[0.0;2];groups];
    let mut counts=vec![0_usize;groups];
    let mut i=0;
    let alarm=|p:f64|if kind==1 {p<0.5} else {6.0*(1.0-p)>=1.0};
    for &(g,n) in spans {
        assert!(g<groups && n>0);
        let mut totals=[0.0;2];
        for _ in 0..n {
            let y=(labels[i/8]>>(i%8)) & 1;
            let pair=[data.prob(),data.prob()];
            let adjusted=0.75*pair[0]+0.225;
            assert!((adjusted-pair[1]).abs() < 3e-7);
            let fires=pair.map(alarm);
            assert_eq!(alarm(adjusted),fires[1]);
            for j in 0..2 {
                totals[j]+=(pair[j]-y as f64).powi(2);
                if y==0 && !fires[j] { e.missed[j]+=1; }
                if y==1 && fires[j] { e.fp[j]+=1; }
            }
            if y==0 && fires[0] && !fires[1] { e.added.push(i); }
            if y==0 && !fires[0] && fires[1] { e.saved+=1; }
            i+=1;
        }
        counts[g]+=1;
        for j in 0..2 {loss[g][j]+=totals[j]/n as f64;}
    }
    assert_eq!(i.div_ceil(8),labels.len());
    for g in 0..groups {
        assert!(counts[g]>0);
        for j in 0..2 { e.brier[j]+=loss[g][j]/counts[g] as f64/groups as f64; }
    }
    assert_eq!(e.missed[0]+e.added.len(),e.missed[1]+e.saved);
    e
}
fn record(c:&mut Coordinator,o:Obs,proof:Digest32)->art::LearningIterationReceiptV1 {
    let s=c.snapshot();
    art::LearningIterationReceiptV1{operation_id:s.request.operation_id.clone(),predecessor:s.head_digest,
        actor_id:s.owners.owner(o.stage()).clone(),evidence_digest:proof,
        observed_unix_seconds:s.receipts.len() as u64+1,observation:o}
}
fn emit(c:&mut Coordinator,o:Obs,proof:Digest32) {
    let next=record(c,o,proof);
    let head=c.record(next.clone(),50).expect("valid stage");
    assert_eq!(c.record(next,50),Ok(head));
}
fn veto(kind:usize,width:usize,source:Digest32,archive:Digest32,pins:[Digest32;7],e:&Evidence) {
    let [book,input,old,new,old_file,new_file,records]=pins;
    assert_ne!(old,new);
    let rule=d("hcsn.pred.row8.scale-075.offset-0225");
    let profile=d(&format!("hcsn.{kind}.{width}.v1.no-new-miss.repo-brier.{archive}"));
    let selected=art::CellCompatibilityBundleV1{
        artifact_id:id("original"),generation:Generation::new(1).unwrap(),
        components:art::CellBundleComponentsV1{base:book,organ_adapter:None,cell_adapter:Some(input),
            heads:old,composition:d(&format!("hcsn.{width}")),encoder:d("signed-bit"),
            tokenizer:d("numeric"),normalizer:d("identity"),calibration:d("fixture"),
            numeric_profile:d("FP32.Q24"),output_schema:d("PRED0"),
            state_schema:d(&format!("state.{width}")),state_semantics:d("dual-clock")},
        training_lineage:None,rollback_predecessor:None};
    let head=selected.digest().unwrap();
    let mut candidate=selected.clone();
    candidate.artifact_id=id("candidate");
    candidate.generation=Generation::new(2).unwrap();
    candidate.components.heads=new;
    candidate.rollback_predecessor=Some(head);
    // The historical panel is only used for evaluation. No target enters the fixed rule.
    let recipe=d(&format!("frozen-direct-edit:{old_file}:{rule}"));
    candidate.training_lineage=Some(art::CellTrainingLineageV1{source_bundle:head,
        dataset:recipe,update_rule:rule,evaluation_profile:profile});
    let child=candidate.digest().unwrap();
    let task=d(&format!("archive-replay:{source}:{records}:{width}"));
    let request=art::LearningIterationRequestV1{
        operation_id:id(&format!("history-{kind}-{width}")),principal_id:id("fixture"),agent_id:id("shadow"),
        cell_id:id("cell"),source_run_id:id("history"),completed_task_receipt:task,
        selected_artifact_digest:old_file,evaluation_profile:profile,selected_bundle:selected.clone(),
        envelope:art::IterationEnvelopeV1{envelope_id:id("offline"),base_commit:d("f49b329c"),
            base_tree:d("0a492d6f"),objective_digest:d("no-new-miss"),grammar_digest:d("hcsn"),
            maximum_files:1,maximum_diff_bytes:65536,maximum_candidates:1,maximum_parallel_sandboxes:1,
            expiry_unix_seconds:1000},
        budget:art::LearningIterationBudgetV1{maximum_dataset_rows:1,maximum_dataset_bytes:1024,
            maximum_training_steps:1,maximum_training_milliseconds:1,maximum_artifact_bytes:65536}};
    let actors=art::LearningIterationOwnersV1{evidence_trust_digest:d("offline-fixture"),
        experience:id("experience"),dataset:id("recipe"),trainer:id("edit"),evaluator:id("audit"),
        proposal:id("proposal"),selector:id("local-choice"),next_use_observer:id("observer")};
    let scope=art::FrozenLearningScopeV2::freeze(&request,&actors,art::LearningUpdateScopeV2::Cell,rule).unwrap();
    let mut c=Coordinator::new(request,actors).unwrap().with_frozen_scope(scope.clone()).unwrap();
    emit(&mut c,Obs::Experience{episode_digest:records,completed_task_receipt:task},task);
    emit(&mut c,Obs::Dataset{snapshot_digest:recipe,episode_digest:records,
        withdrawal_frontier:source,rows:1,bytes:32},recipe);
    emit(&mut c,Obs::Training{candidate:Box::new(candidate),steps:1,milliseconds:1,
        artifact_bytes:4*(width+1) as u64},new_file);
    let decision=e.verdict();
    let audit=d(&format!("{archive}:{records}:{profile}:{:?}:{:?}:{:?}",e.missed,e.fp,e.added));
    emit(&mut c,Obs::Evaluation{candidate_bundle:child,evaluation_profile:profile,disposition:decision},audit);
    assert_eq!(c.disposition(),art::LearningIterationDispositionV1::NoUpdate);
    assert_eq!(c.next_task_bundle(),Some(&selected));
    assert_eq!(c.next_stage(),Some(art::LearningIterationStageV1::Selection));
    let old_snapshot=c.snapshot().clone();
    let forbidden=record(&mut c,Obs::Selection{candidate_bundle:child,selection_digest:audit},audit);
    assert_eq!(c.record(forbidden,50),Err(art::LearningIterationError::ContextMismatch));
    assert_eq!(*c.snapshot(),old_snapshot);
    // Probe a local retention acknowledgement. No signed selection or NextUse is fabricated.
    let keep=d(&format!("offline-retain:{head}:{audit}"));
    emit(&mut c,Obs::Selection{candidate_bundle:head,selection_digest:keep},keep);
    let restored=Coordinator::from_snapshot(c.snapshot().clone()).unwrap().with_frozen_scope(scope).unwrap();
    assert_eq!(restored.snapshot().receipts.len(),5);
    assert_eq!(restored.next_stage(),Some(art::LearningIterationStageV1::NextUse));
    assert_eq!(restored.disposition(),art::LearningIterationDispositionV1::NoUpdate);
}

#[test]
fn history_veto() {
    let raw=include_str!("history.hex").trim().as_bytes();
    assert_eq!(raw.len(),62434);
    let bytes:Vec<_>=raw.chunks_exact(2).map(|p|u8::from_str_radix(
        std::str::from_utf8(p).unwrap(),16).unwrap()).collect();
    let archive=digest(&bytes);
    assert_eq!(archive.to_string(),"f685a3c95c2681cb0cda5ea905e13be7fe636e77f50f49d9d99482ac780f5bfc");
    let mut r=Rows(&bytes);
    assert_eq!(r.take(8),b"HCSNHST1");
    assert_eq!(r.pin().to_string(),"29a266de424cbe9aee465b47fb329a4e65d176c6bacbdad5d783f313c6fc26d2");
    let mut total=0;
    for expected in [(1,22,64,3,256),(2,12,40,1,2918)] {
        let actual=(r.byte(),r.byte(),r.byte(),r.byte(),r.two());
        assert_eq!(actual,expected);
        let (kind,groups,streams,models,targets)=actual;
        let source=r.pin();
        let spans:Vec<_>=(0..streams).map(|_|(r.byte(),r.two())).collect();
        assert_eq!(spans.iter().map(|x|x.1).sum::<usize>(),targets);
        let labels=r.take(targets.div_ceil(8));
        for j in 0..models {
            let width=r.two();
            assert_eq!(width,[1024,2048,2560][j]);
            let pins:[Digest32;7]=std::array::from_fn(|_|r.pin());
            let e=evaluate(&mut r,kind,groups,&spans,labels);
            veto(kind,width,source,archive,pins,&e);
            if kind==1 {
                assert_eq!((e.missed,e.fp),([6,7],[4,0]));
                assert_eq!(e.added,vec![150]);
                assert!(e.brier[1]<e.brier[0]);
            } else {
                assert_eq!((e.missed,e.fp),([83,88],[426,368]));
                assert_eq!(e.added,vec![170,594,1491,1662,1959]);
                assert!(e.brier[1]>e.brier[0]);
            }
            assert_eq!(e.saved,0);
            total+=targets;
            println!("HISTORY panel={kind} width={width} brier={:.12},{:.12} fn={},{} fp={},{} added={} NoUpdate",
                e.brier[0],e.brier[1],e.missed[0],e.missed[1],e.fp[0],e.fp[1],e.added.len());
        }
    }
    assert_eq!(total,3686);
    assert!(r.0.is_empty());
    println!("VETO pairs=3686 targets=3174 blocked=4 local_retained=4 next_use=0 authority=DENY_ALL");
}
