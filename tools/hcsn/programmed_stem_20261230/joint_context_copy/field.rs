// Fixed hand-written readout. Only past, terminated tokens can become source entries.
const WIN: usize = 1024;
const MAX: usize = 32;
const WIDTH: usize = 55;
const HARD: usize = 7;
const N: usize = 10;
type Stamp = [u8; 12];
#[derive(Clone, Copy, Debug, PartialEq)]
struct Word {
    n: usize,
    data: [u8; MAX],
}
impl Word {
    fn from(raw: &[u8]) -> Option<Self> {
        if raw.len() > MAX {
            return None;
        }
        let mut data = [0; MAX];
        data[..raw.len()].copy_from_slice(raw);
        Some(Self { n: raw.len(), data })
    }
    fn bytes(&self) -> &[u8] {
        &self.data[..self.n]
    }
    fn name(&self) -> bool {
        self.n > 0 && (self.data[0].is_ascii_alphabetic() || self.data[0] == b'_')
    }
}
fn word(x: u8) -> bool {
    x.is_ascii_alphanumeric() || x == b'_'
}
fn start(raw: &[u8], mut at: usize) -> usize {
    while at > 0 && word(raw[at - 1]) {
        at -= 1;
    }
    at
}
fn skip(raw: &[u8], mut at: usize) -> usize {
    while at > 0 && matches!(raw[at - 1], b' ' | b'\t') {
        at -= 1;
    }
    at
}
fn parse(raw: &[u8]) -> Option<(Word, usize)> {
    let pos = skip(raw, raw.len());
    if pos == 0 || raw.len() - pos > 8 || !matches!(raw[pos - 1], b'=' | b':') {
        return None;
    }
    let end = skip(raw, pos - 1);
    if pos - 1 - end > 8 {
        return None;
    }
    let key = Word::from(&raw[start(raw, end)..end])?;
    if !key.name() {
        return None;
    }
    Some((key, raw.len() - pos))
}
#[derive(Clone, Copy, PartialEq, Debug)]
struct Chunk {
    key: Option<(Word, usize)>,
    tag: Option<Stamp>,
    stem: Word,
    offset: usize,
    line: usize,
}
#[derive(Clone, Debug, PartialEq)]
struct Entries {
    history: [u8; 128],
    read: usize,
    line: usize,
    records: VecDeque<Chunk>,
    tokens: VecDeque<Chunk>,
}
fn retain_recent(items: &mut VecDeque<Chunk>, item: Chunk, cap: usize) {
    if items.len() == cap {
        items.pop_front();
    }
    items.push_back(item);
}
impl Entries {
    fn new() -> Self {
        Self {
            history: [0; 128],
            read: 0,
            line: 0,
            records: VecDeque::with_capacity(64),
            tokens: VecDeque::with_capacity(128),
        }
    }
    fn view(&self) -> Option<Chunk> {
        let raw = &self.history[128 - self.read.min(128)..];
        let cut = start(raw, raw.len());
        let stem = Word::from(&raw[cut..])?;
        let tag = if cut >= 12 {
            Some(raw[cut - 12..cut].try_into().unwrap())
        } else {
            None
        };
        Some(Chunk {
            key: parse(&raw[..cut]),
            tag,
            stem,
            offset: self.read - stem.n,
            line: self.line,
        })
    }
    fn offer(&self, c: &Chunk, scope: bool, check: bool, wide: bool) -> Option<u8> {
        let (key, padding) = c.key?;
        let limit = if wide { 64 } else { 16 };
        let age = if wide { 4096 } else { WIN };
        let item = self
            .records
            .iter()
            .rev()
            .take(limit)
            .find(|z| z.key.unwrap().0 == key)?;
        let prefix = c.stem.bytes();
        // Binary predicates connected by an integer threshold, all five required.
        let inputs = [
            (!scope || item.line == c.line),
            c.offset - item.offset <= age,
            item.key.unwrap().1 == padding,
            (!check || item.stem.bytes().starts_with(prefix)),
            prefix.len() < item.stem.n,
        ];
        let weight = [1_i32; 5];
        let pass: i32 = inputs
            .iter()
            .zip(weight)
            .map(|(&flag, w)| flag as i32 * w)
            .sum();
        if pass == 5 {
            Some(item.stem.data[prefix.len()])
        } else {
            None
        }
    }
    fn lexical(&self, c: &Chunk) -> Option<u8> {
        let stem = c.stem.bytes();
        let mut tagged = None;
        let mut count = 0;
        let mut agree = true;
        let mut prefix = None;
        let mut ok = true;
        for item in self.tokens.iter().rev() {
            if c.offset - item.offset > WIN {
                break;
            }
            if c.tag.is_some() && item.tag == c.tag {
                count += 1;
                if tagged.is_some() && tagged != Some(item.stem) {
                    agree = false;
                }
                tagged = Some(item.stem);
            }
            if stem.len() >= 4 && item.stem.bytes().starts_with(stem) {
                let token = item.stem.bytes().get(stem.len()).copied();
                if token.is_none() || (prefix.is_some() && prefix != token) {
                    ok = false;
                }
                prefix = token;
            }
        }
        if count >= 2 && agree {
            let past = tagged.unwrap();
            if past.bytes().starts_with(stem) && past.n > stem.len() {
                return Some(past.data[stem.len()]);
            }
        }
        if ok { prefix } else { None }
    }
    fn propose(&self, v: Option<Chunk>) -> [Option<u8>; 6] {
        let Some(c) = v else {
            return [None; 6];
        };
        let primary = self.offer(&c, true, true, false);
        // The lexical-only path operates exclusively outside assignments.
        let lex = if c.key.is_none() {
            self.lexical(&c)
        } else {
            None
        };
        [
            primary.or(lex),
            primary,
            lex,
            self.offer(&c, false, true, false).or(lex),
            self.offer(&c, true, false, false).or(lex),
            self.offer(&c, true, true, true).or(lex),
        ]
    }
    fn push(&mut self, v: Option<Chunk>, y: u8) {
        if !word(y) {
            if let Some(c) = v {
                if c.stem.n > 0 && c.key.is_some() {
                    retain_recent(&mut self.records, c, 64);
                }
                if c.stem.n >= 4 && c.stem.name() {
                    retain_recent(&mut self.tokens, c, 128);
                }
            }
        }
        if y == b'\n' {
            self.line += 1;
        }
        self.history.copy_within(1.., 0);
        self.history[127] = y;
        self.read += 1;
    }
}
#[derive(Clone, Copy, Debug, PartialEq)]
struct Pair {
    key: u64,
    value: u8,
}
#[derive(Clone, Debug, PartialEq)]
struct Direct {
    h: u64,
    t: usize,
    pairs: VecDeque<Pair>,
    dict: std::collections::HashMap<u64, (usize, u8)>,
}
struct Kernel {
    decay: [f64; WIN],
    score: [f64; 9],
}
fn dist(x: u64, y: u64) -> usize {
    let mut z = x ^ y;
    z |= z >> 4;
    z |= z >> 2;
    z |= z >> 1;
    (z & 0x0101010101010101).count_ones() as usize
}
impl Kernel {
    fn new() -> Self {
        Self {
            decay: std::array::from_fn(|i| (-(i as f64) / 256.).exp()),
            score: std::array::from_fn(|i| (-4. * i as f64).exp()),
        }
    }
}
impl Direct {
    fn new() -> Self {
        Self {
            h: 0,
            t: 0,
            pairs: VecDeque::with_capacity(WIN),
            dict: std::collections::HashMap::with_capacity(WIN),
        }
    }
    fn last(&self) -> Option<u8> {
        self.dict.get(&self.h).map(|z| z.1)
    }
    fn attention(&self, weights: &Kernel) -> Option<(Law, bool)> {
        if self.pairs.is_empty() {
            return None;
        }
        let mut exact = false;
        let mut p = [0.; 256];
        let mut total = 0.;
        for (k, entry) in self.pairs.iter().rev().enumerate() {
            let d = dist(self.h, entry.key);
            exact |= d == 0;
            let mass = weights.score[d] * weights.decay[k];
            p[entry.value as usize] += mass;
            total += mass;
        }
        for t in &mut p {
            *t /= total;
        }
        Some((p, exact))
    }
    fn push(&mut self, y: u8) {
        if self.t >= 8 {
            if self.pairs.len() == WIN {
                let stale = self.pairs.pop_front().unwrap();
                if self.dict.get(&stale.key).unwrap().0 == self.t - WIN {
                    self.dict.remove(&stale.key);
                }
            }
            self.dict.insert(self.h, (self.t, y));
            self.pairs.push_back(Pair {
                key: self.h,
                value: y,
            });
        }
        self.h = self.h << 8 | y as u64;
        self.t += 1;
    }
}
#[derive(Clone, Debug, PartialEq)]
struct Extra {
    fields: Entries,
    window: Direct,
}
impl Extra {
    fn new() -> Self {
        Self {
            fields: Entries::new(),
            window: Direct::new(),
        }
    }
}
