pub fn extend(g: u64, c: &Control, h: &Readout, s: &Spec, v: Case, age: u64) -> u8 {
    let mut rt = open(g, s, true, false).unwrap();
    let mut model = Local {
        head: h,
        cfg: &s.definition.runtime,
        calls: 0,
    };
    let o = tick(&mut rt, &mut model, c, v, age + 1, g);
    assert_eq!(model.calls, 1);
    o.signal
        .signals_q24
        .iter()
        .enumerate()
        .max_by_key(|v| v.1)
        .unwrap()
        .0 as u8
}
