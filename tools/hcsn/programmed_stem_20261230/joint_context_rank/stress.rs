
// Purposely adversarial outcomes on a prior stream only. Never used for held-out selection.
fn main() {
    let mut source = std::io::BufReader::new(std::io::stdin().lock());
    let mut sink = std::io::BufWriter::new(std::io::stdout().lock());
    let mut state = State::new();
    let mut budget = Budget::new();
    let (mut challenged, mut changed, mut first_empty) = (0_u64, 0_u64, None);
    loop {
        let now = Now::before(&state, &budget);
        let mut y = [0; 1];
        if source.read(&mut y).unwrap() == 0 { break; }
        let winner = route::top(&now.values[17]);
        if [DUAL, DUAL_FREE].iter().any(|&i| route::top(&now.deck.p[i]) != winner) {
            challenged += 1;
            changed += (y[0] as usize != winner) as u64;
            y[0] = winner as u8;
        }
        now.settle(&mut state, &mut budget, y[0]);
        if budget.hits[DUAL] == 0 && first_empty.is_none() { first_empty = Some(state.clock.seen); }
        sink.write_all(&y).unwrap();
    }
    sink.flush().unwrap();
    eprintln!("{} {} {} {} {}",challenged,changed,first_empty.unwrap_or(0),budget.hits[DUAL],budget.hits[DUAL_FREE]);
}
