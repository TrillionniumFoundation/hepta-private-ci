    let (tag,bad,alternate)=if i==1 {
        let frame=seq.failed.into_iter().find(|(mode,frame)|{
            *mode=="exit" && frame.reply.len()==192
        }).unwrap().1;
        assert_ne!(frame.status,0);
        assert_eq!(frame.source,seq.accepted.source);
        assert_eq!(frame.reply,seq.accepted.reply);
        ("exit",frame,Value::Null)
    } else {
        let (other,observed)=replies(&plan.size,i,3,&pending.snapshot,&row,true);
        let actual=other.accepted;
        identical_reply(&seq.accepted,&actual);
        let mut payload=vec![actual.status];
        payload.extend_from_slice(&actual.source);
        payload.extend_from_slice(&actual.reply);
        assert_eq!(payload.len(),513);
        let path=f.0.join("other-source");
        save(&path,&payload);
        assert_eq!(checked(std::fs::read(&path)),payload);
        let proof=json!({"wire":observed,"file":Digest32::of_bytes(&payload).to_string(),
                         "answer":Digest32::of_bytes(&actual.reply).to_string(),"status":actual.status});
        ("request",actual,proof)
    };

