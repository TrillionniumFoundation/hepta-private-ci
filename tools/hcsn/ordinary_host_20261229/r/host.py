"""Expand the public Q fixture to three authenticated starts, not a manual admission."""
import json
from horizon import HERE,THIRD
import ett
from dual import subs,rep
from unittest.mock import patch

labels=json.loads((HERE/'SERIES.json').read_bytes())
ACTOR='int02_hia_rollback'
first=ett.rust

def rust(roots):
    with patch.object(ett,'ACTOR',ACTOR),patch.object(ett,'labels',labels),patch.object(ett,'HERE',HERE.parent/'q'):
        t=first(roots).decode()
    t=subs(t,
     ('let mut identity_bytes=b"fixture.hcsn.pair.v1','let final_prompt=crate::fixture(2)?.0;\n        let mut identity_bytes=b"fixture.hcsn.triple.v1'),
     ('[&prompt,&alternate]','[&prompt,&alternate,&final_prompt]'),
     ('let second=crate::registered::register','let mut second=crate::registered::register'),
     ('        registration.registry=second.registry;','''        let third=crate::registered::register(&canonical,&identity.home_root,&final_prompt,plan,2);
        assert_ne!(third.registry,second.registry);
        assert_eq!(registration.tuple.digest(),third.tuple.digest());
        registration.registry=third.registry;
        second.registry=third.registry;'''),
     ('reg:registration,second,signing:', 'reg:registration,second,third,signing:'),
     ('pub second:Registration,','pub second:Registration,\n    pub third:Registration,'),
     ('maximum_records:2,','maximum_records:3,'),
     ('assert!(j<2);','assert!(j<3);'),
     ('agent.clone().to_string(), 2).await?','agent.clone().to_string(), 3).await?'),
     ('if record.snapshot.run_id.as_str()==crate::record::RUN {1} else {2}', 'match record.snapshot.run_id.as_str(){crate::record::RUN=>1,crate::record::NEXT=>2,crate::record::FINAL=>3,_=>panic!("unexpected run")}'),
     ('if self.seen.lock().unwrap().prior.is_none(){\n            crate::record::RUN\n        } else {crate::record::NEXT}',
      'match self.seen.lock().unwrap().opens{1=>crate::record::RUN,2=>crate::record::NEXT,3=>crate::record::FINAL,_=>panic!("unexpected open")}'),
     ('            assert_eq!(record.snapshot.run_id.as_str(),crate::record::NEXT);\n            assert_eq!(seen.opens,1);',
      '''            assert!((1..=2).contains(&seen.opens));
            assert_eq!(record.snapshot.run_id.as_str(),if seen.opens==1 {crate::record::NEXT}else{crate::record::FINAL});'''),
     ('            (&self.second,head)','            (if seen.opens==1 {&self.second}else{&self.third},head)'),
     ('pub const NEXT:&str=', 'pub const FINAL:&str="run.int02.recovered";\npub const NEXT:&str='),
     ('first:&AuthBusObjectiveIngress,event:Digest32,head:Digest32)','first:&AuthBusObjectiveIngress,event:Digest32,head:Digest32,third:bool)'),
     ('body.run_id=NEXT.to_owned();','body.run_id=if third{FINAL}else{NEXT}.to_owned();'),
     ('StableId::new("message.int02.successor")?','StableId::new(if third{"message.int02.recovered"}else{"message.int02.successor"})?'),
     ('sequence:2,expires_at_ms:now_ms()', 'sequence:if third{3}else{2},expires_at_ms:now_ms()'),
     ('sequence:2,expires_at_ms:claims.', 'sequence:claims.sequence,expires_at_ms:claims.'),
     ('        assert_eq!(ledger.len(),2);','''        let third=ledger.len()==4;
        let step:usize=if third{2}else{1};
        let name=if third{crate::record::FINAL}else{crate::record::NEXT};
        assert_eq!(ledger.len(),step*2);'''),
     ('ledger[1].event_digest,event','ledger[step*2-1].event_digest,event'),
     ('ledger[1].chain_digest,head','ledger[step*2-1].chain_digest,head'),
     ('            assert_eq!(state.opens,1);\n            assert!(state.prior.is_none());',
      '''            assert_eq!(state.opens,step);
            if third{assert_eq!(state.prior,Some((ledger[1].event_digest,ledger[1].chain_digest)));}
            else{assert!(state.prior.is_none());}'''),
     ('&self.ingress.request,event,head)?','&self.ingress.request,event,head,third)?'),
     ('let episode=owners::id(crate::record::NEXT)?;', 'let episode=owners::id(name)?;'),
     ('let (_,reference)=crate::fixture(1)?;', 'let (_,reference)=crate::fixture(step)?;'),
     ('assert_eq!(receipt.run_id,crate::record::NEXT);','assert_eq!(receipt.run_id,name);'),
     ('assert_eq!(actual.publication_sequence(),2);','assert_eq!(actual.publication_sequence(),(step+1) as u64);'),
     ('assert_eq!(state.opens,2);','assert_eq!(state.opens,step+1);'),
     ('crate::record::NEXT=>1,_=>return Err("wrong owner"', 'crate::record::NEXT=>1,crate::record::FINAL=>2,_=>return Err("wrong owner"'),
     ('    let mut confirmed=None;','    let mut confirmed=None;\n    let mut restoration=None;'),
     ('    for index in 0usize..2 {','    for index in 0usize..3 {'),
     ('        } else {\n            labels::check_child','        } else if index==1 {\n            labels::check_child'),
     ('labels::check_child(confirmed.ok_or("unconfirmed first")?,&scheduled,&observed)?;','''labels::check_child(confirmed.ok_or("unconfirmed first")?,&scheduled,&observed)?;
        } else {
            eprintln!("Step42N");
            labels::check_restore(restoration.ok_or("missing measured gate")?,&scheduled,&observed)?;'''),
     ('        if index==0{confirmed=Some(signed);}', '''        if index==0{confirmed=Some(signed);}
        if index==1{
            let mut parent=observed.clone();
            parent["scores_q24"][8]=observed["alternate_q24"].clone();
            let baseline=labels::score(1,&serde_json::to_string(&parent)?)?.1;
            restoration=Some(signed.raw()<baseline.raw());
            assert_eq!(restoration,Some(true));
            eprintln!("Step40N");
        }'''),
     ('if index==0 { host.next(last.event_digest,last.chain_digest).await?; }',
      'if index<2 { host.next(last.event_digest,last.chain_digest).await?; eprintln!("Step41N"); }'),
     ('assert_eq!(host.records().await?.len(),4);','assert_eq!(host.records().await?.len(),6);'),
     ('assert_eq!(actual.len(),2);','assert_eq!(actual.len(),3);\n    assert_eq!(actual[0].1,actual[2].1);'),
     ('assert_eq!(prior.len(),4);','assert_eq!(prior.len(),6);'),
     ('assert_eq!(anchor.sequence,6);','assert_eq!(anchor.sequence,9);'),
     ('assert_eq!(anchor.sequence,4);','assert_eq!(anchor.sequence,6);'),
     ('assert_eq!(anchor.chain_digest,prior[3].chain_digest);','assert_eq!(anchor.chain_digest,prior[5].chain_digest);'),
     ('prior[(1-i)*2+1]','prior[((i+1)%3)*2+1]'),
     ('let len=4+i;','let len=6+i;'),
     ('six-record fixture','nine-record fixture'),
     ('LedgerAnchor{sequence:4,','LedgerAnchor{sequence:6,'),
     ('assert_eq!(view.records().len(),6);','assert_eq!(view.records().len(),9);'),
     ('    for i in 0..2 {','    for i in 0..3 {'),
     ('&view.records()[4+i].event','&view.records()[6+i].event'),
     ('const BITS:[[u8;4];2]','const BITS:[[u8;4];3]'),
     ('const PROOFS:[&str;2]','const PROOFS:[&str;3]'),
     ('[31u64,35][index]', '[31u64,35,39][index]'),
     ('for key in [SOURCE,PLAN]', 'for key in [SOURCE,if index==2{"'+THIRD+'"}else{PLAN}]'),
     ('pub fn check_child(', (HERE/'restore.rs').read_text()+'\npub fn check_child('))
    return t.encode()
