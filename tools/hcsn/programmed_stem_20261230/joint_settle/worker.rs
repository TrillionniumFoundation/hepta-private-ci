// One physical process, one block. Reuse the previous rank and mass codecs unmodified.
pub fn lane(message: &serde_json::Value, i: usize) -> R<()> {
    let c = config(true);
    let seq = message["seq"].as_u64().unwrap();
    let context = serde_json::to_vec(&message["context"]).unwrap();
    let key = Key {
        model: crate::bank::hash(&context),
        seq,
        epoch: 2,
        job: 1,
        request: seq + 1000,
        expires: seq * 100 + 50,
    };
    let old = crate::unpack(&message["state"]);
    let drive: [i64; 16] = serde_json::from_value(message["input"].clone()).unwrap();
    let peer: [i64; 8] = serde_json::from_value(message["peer"].clone()).unwrap();
    check(drive.iter().all(|x| (-H..=H).contains(x)), "input")?;
    let mode = message["fault"].as_str().unwrap();
    let mut draft = candidates(&c, &old, &peer, &drive, false);
    let mut rank = pipe_exchange(
        key,
        i,
        1,
        first_round(&c, &draft, Method::Confirmed, Fault::None, i),
    )?;
    let own = boundary(&draft, Method::Confirmed).max(i as i64);
    let (size, upper) = rank_format(&c, Method::Confirmed);
    let other = if i == 0 {
        rank.get(size - 1)? + 1
    } else {
        rank.get(size)?
    };
    rank.end()?;
    check(other <= upper, "boundary")?;
    let n = if other > own || (other == own && i == 1) {
        1
    } else {
        2
    };
    apply(&c, &mut draft, n);
    let decision = Some(n == 2 - i);
    let mass = second_round(&draft.block, true, true, decision, false, mode == "both");
    let wire = pipe_exchange(key, i, 2, mass)?;
    let (remote, _) = read_second(wire, true, true, decision)?;
    let total = remote + l1(&draft.block.eligibility);
    if mode == "stop" && i == 0 {
        std::process::exit(73);
    }
    let mut final_message = Bits::default();
    final_message.put(total, 33);
    let mut audit = pipe_exchange(key, i, 4, final_message)?;
    check(audit.get(33)? == total, "mass disagreement")?;
    audit.end()?;
    normalize(&mut draft.block, total);
    if mode == "position" && i == 0 {
        let v = &mut draft.block.eligibility;
        if let Some(j) = (1..8).find(|&j| v[j] != v[0]) {
            v.swap(0, j);
        }
    }
    crate::answer(serde_json::json!({
       "seq":seq,"lane":i,"context":message["context"],"total":total,"block":crate::array(&draft.block)
    }));
    Ok(())
}
