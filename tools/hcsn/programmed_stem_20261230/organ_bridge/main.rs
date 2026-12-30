//! HCA1 laboratory replay with a shared Hepta encoder and authority-free typed cells.
#![forbid(unsafe_code)]

mod cells;
mod state;

use codex_hepta_neuron::*;
use codex_hepta_types::{CellDefinitionV2, Digest32, Generation, StableId};
use state::{Checkpoint, State};
use std::io::{self, Read};
use std::fmt::Write;

const TABLE: &[u8;192] = include_bytes!("route.bin");
const TABLE_PIN: &str = "53754da632d3f0810f579b0aaa9813c560faf3ac02d0b21b467e558a9a5b1b76";
const WIRE_PIN: &str = "f51fe40f2c3aa5becb5d506b8d5958ea0d590890fa7f03f701a39386ec9d59d1";
const Q: i64 = 1<<24;
type ResultV<T> = Result<T, &'static str>;
fn require(ok: bool, reason: &'static str) -> ResultV<()> { if ok { Ok(()) } else { Err(reason) } }
fn hash(b: &[u8]) -> Digest32 { Digest32::of_bytes(b) }
fn id(s: &str) -> StableId { StableId::new(s).unwrap() }

fn parse(data: &[u8]) -> ResultV<Vec<Vec<u8>>> {
    require(data.len()==317 && &data[..4] == b"HCA1" && data[4..8] == 277u32.to_be_bytes(), "header")?;
    require(hash(&data[8..285]).as_array()[..] == data[285..], "checksum")?;
    require(hash(data).to_string() == WIRE_PIN && data[8..11] == [11,1,224], "source")?;
    let mut rest = &data[43..285];
    let mut rows = Vec::new();
    for i in 1..=11u8 {
        require(rest.len()>=20 && rest[0]==i && (1..=3).contains(&rest[1])
            && (1..=2).contains(&rest[2]) && rest[19] <= 96, "request")?;
        let n = 20+usize::from(rest[19]);
        require(rest.len()>=n, "length")?;
        rows.push(rest[..n].to_vec());
        rest = &rest[n..];
    }
    require(rest.is_empty(), "trailing")?;
    Ok(rows)
}

fn packet_controls(data: &[u8]) -> ResultV<usize> {
    for i in 0..data.len() {
        let mut bad = data.to_vec();
        bad[i] ^= 1;
        require(parse(&bad).is_err(), "mutation")?;
    }
    let mut edited = data.to_vec();
    edited[60] ^= 1;
    let trailer = hash(&edited[8..285]);
    edited[285..].copy_from_slice(trailer.as_array());
    require(parse(&edited).err() == Some("source"), "rehashed")?;
    require(parse(&data[1..]).is_err(), "short")?;
    edited = data.to_vec();
    edited.push(0);
    require(parse(&edited).is_err(), "extra")?;
    Ok(data.len()+3)
}

// One fully determined forward, with a table emitted by the existing native HIA operators.
struct Driver { calls: usize, faulty: bool }

impl SharedEncoderDriver for Driver {
    fn encode(&mut self, request: &SharedEncoderRequestV1)
        -> Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        self.calls += 1;
        let x = &request.input_features_q24;
        if x.len()<21 || x.iter().any(|v| *v < 0 || *v >= Q || (*v & 65535) != 0) {
            return Err(SharedEncoderDriverError::Rejected);
        }
        let op = (x[2]>>16) as usize;
        let kind = (x[3]>>16) as usize;
        if !(1..=3).contains(&op) || !(1..=2).contains(&kind) {
            return Err(SharedEncoderDriverError::Rejected);
        }
        let mask = (1usize<<(op-1)) | (1usize<<(kind+2));
        let mut y: Vec<i64> = TABLE[6*mask..6*mask+6].iter().map(|b| Q*i64::from(*b)).collect();
        y.extend_from_slice(x);
        Ok(SharedEncoderOutputV1 {
            request_id: request.request_id.clone(), generation: request.generation,
            encoder_digest: request.encoder_digest, input_digest: request.input_digest,
            feature_digest: if self.faulty { Digest32::ZERO }
                else { canonical_shared_encoder_feature_digest_v1(&y) },
            feature_vector_q24: y,
        })
    }
}

fn request(n: usize, row: &[u8], reverse: bool) -> SharedEncoderRequestV1 {
    let x: Vec<i64> = std::iter::once(u8::from(reverse)).chain(row.iter().copied())
        .map(|v| i64::from(v)<<16).collect();
    SharedEncoderRequestV1 {
        request_id: id(&format!("hepta.lab:step-{n}")), generation: Generation::new(1).unwrap(),
        encoder_digest: hash(TABLE), input_digest: canonical_shared_encoder_input_digest_v1(&x),
        input_features_q24: x,
    }
}

fn owner(faulty: bool) -> SharedEncoderOwnerV1<Driver> {
    SharedEncoderOwnerV1::new(hash(TABLE), Generation::new(1).unwrap(), Driver{calls:0,faulty}).unwrap()
}

fn owner_controls(row: &[u8], ids: &[StableId]) -> ResultV<usize> {
    use SharedEncoderError::*;
    let mut test = owner(true);
    let good = request(1,row,false);
    let mut bad = good.clone();
    bad.generation = Generation::new(2).unwrap();
    require(test.encode_for_cells(&bad,ids) == Err(GenerationMismatch), "generation")?;
    bad = good.clone();
    bad.input_digest = hash(b"wrong");
    require(test.encode_for_cells(&bad,ids) == Err(InputDigestMismatch), "input binding")?;
    bad = good.clone();
    bad.input_features_q24[0] = 8*Q+1;
    require(test.encode_for_cells(&bad,ids) == Err(InputRangeViolation), "bound")?;
    let duplicate = [ids[0].clone(),ids[0].clone()];
    require(test.encode_for_cells(&good,&duplicate) == Err(DuplicateCellId(ids[0].to_string())), "duplicate")?;
    require(test.encode_for_cells(&good,ids) == Err(OutputDigestMismatch), "output binding")?;
    require(test.into_driver().calls == 1, "owner calls")?;
    Ok(5)
}

fn decode(v: &[i64], reverse: bool) -> ResultV<(usize,Vec<u8>)> {
    require(v.len()>=27 && v[6]==(i64::from(u8::from(reverse))<<16), "direction")?;
    let routes: Vec<_> = (0usize..6).filter(|&k| v[k]==Q).collect();
    require(routes.len()==1 && v[..6].iter().all(|x| *x==0 || *x==Q), "route")?;
    let row: Vec<u8> = v[7..].iter().map(|x| (x>>16) as u8).collect();
    Ok((routes[0], row))
}

struct Session {
    scope: Digest32, chain: Digest32, cursor: usize,
    state: State, stack: Vec<Checkpoint>, cells: Vec<CellDefinitionV2>,
    ids: Vec<StableId>, encoder: SharedEncoderOwnerV1<Driver>,
    trace: String, step: usize, unseen: usize,
}

impl Session {
    fn guard(&self, row: &[u8], predecessor: Digest32, reverse: bool, link: Digest32) -> ResultV<()> {
        require(predecessor == self.chain, "stale")?;
        if reverse {
            let top = self.stack.last().ok_or("empty")?;
            require(self.cursor == 11 && top.row == row && top.witness == link
                && top.after == self.state.digest(), "rollback")?;
        } else {
            require(self.cursor < 11 && row.first().copied() == Some((self.cursor+1) as u8)
                && link == Digest32::ZERO, "sequence")?;
        }
        Ok(())
    }

    fn apply(&mut self, row: &[u8], predecessor: Digest32, reverse: bool, link: Digest32) -> ResultV<()> {
        self.guard(row,predecessor,reverse,link)?;
        let req = request(self.step+1,row,reverse);
        let batch = self.encoder.encode_for_cells(&req,&self.ids).map_err(|_| "owner")?;
        require(batch.features_for_cell(&id("hepta.lab:unknown")).is_none(), "unknown")?;
        self.unseen += 1;
        let router = batch.features_for_cell(&self.ids[0]).ok_or("router")?;
        let (route, received) = decode(router,reverse)?;
        require(row == received.as_slice(), "transport")?;
        let old = if reverse { self.stack.last() } else { None };
        let mut chosen = None;
        for lane in 0..2 {
            let slice = batch.features_for_cell(&self.ids[lane+1]).ok_or("lane")?;
            require(std::ptr::eq(router,slice), "copy")?;
            let (r, body) = decode(slice,reverse)?;
            require(r == route && body == received, "branch binding")?;
            if let Some(p) = self.state.propose(lane,r,&body,old)? {
                require(chosen.is_none(), "duplicate proposal")?;
                chosen = Some(p);
            }
        }
        let proposal = chosen.ok_or("no branch")?;
        let auditor = batch.features_for_cell(&self.ids[3]).ok_or("audit")?;
        require(std::ptr::eq(router,auditor), "audit copy")?;
        let (ar, bytes) = decode(auditor,reverse)?;
        require(ar==route && bytes==received && route==(bytes[2] as usize-1)*3+bytes[1] as usize-1, "audit route")?;
        self.state.audit(ar,&proposal,reverse)?;
        let before = self.state.digest();
        let after = proposal.state.digest();
        let tick = canonical_feature_vector_digest_v1(auditor);
        let input = batch.input_digest();
        let feature = batch.feature_digest();
        let context = cells::Context {
            scope:self.scope, previous:predecessor, link, input, feature, tick,
            lengths:[req.input_features_q24.len() as u16,router.len() as u16], before, after,
            route, outcome:proposal.outcome, visible:&proposal.visible,
        };
        let (proofs,next) = context.attest(&self.cells)?;
        let line = format!("{} {} {} {route} {} {} {before} {after} {input} {feature} {tick} {link} {} {} {} {} {next}",
            self.step+1,received[0],u8::from(reverse),proposal.outcome,proposal.visible,
            proofs[0],proofs[1],proofs[2],proofs[3]);
        // Apply to the lab store only after all four receipts and the reverse link check.
        if reverse {
            self.stack.pop();
        } else {
            if before != after {
                self.stack.push(Checkpoint{row:received,before:self.state.clone(),after,witness:next});
            }
            self.cursor += 1;
        }
        self.state = proposal.state;
        self.chain = next;
        self.step += 1;
        writeln!(self.trace,"{line}").unwrap();
        Ok(())
    }
}

fn replay(packet: &[u8]) -> ResultV<String> {
    let rows = parse(packet)?;
    require(hash(TABLE).to_string() == TABLE_PIN, "table")?;
    let scope = hash(packet);
    let cells = cells::definitions(scope);
    let ids: Vec<_> = cells.iter().map(|c| c.cell_id.clone()).collect();
    let invalid = packet_controls(packet)?;
    let bindings = owner_controls(&rows[0],&ids)?;
    let authority = cells::denied(&cells)?;
    let mut s = Session{scope,chain:scope,cursor:0,state:State::default(),stack:Vec::new(),
        cells,ids,encoder:owner(false),trace:String::new(),step:0,unseen:0};
    let zero = Digest32::ZERO;
    let mut order = 0;
    for (n,row) in rows.iter().enumerate() {
        if n==1 {
            let before = (s.chain,s.state.digest(),s.cursor,s.stack.len(),s.trace.len());
            for (wrong,head,reason) in [(&rows[0],s.chain,"sequence"),(&rows[2],s.chain,"sequence"),(row,scope,"stale")] {
                require(s.apply(wrong,head,false,zero).err()==Some(reason), "forward test")?;
                order += 1;
            }
            require(before == (s.chain,s.state.digest(),s.cursor,s.stack.len(),s.trace.len()), "forward atomicity")?;
        }
        s.apply(row,s.chain,false,zero)?;
    }
    require(s.stack.len()==6, "depth")?;
    let top = s.stack.last().unwrap().clone();
    let snapshot = (s.chain,s.state.digest(),s.step,s.stack.len(),s.trace.len());
    for (wrong,link) in [(&rows[7],top.witness),(&top.row,zero)] {
        require(s.apply(wrong,s.chain,true,link).err()==Some("rollback"), "reverse test")?;
        order += 1;
    }
    require(snapshot == (s.chain,s.state.digest(),s.step,s.stack.len(),s.trace.len()), "reverse atomicity")?;
    while let Some(target) = s.stack.last().cloned() {
        s.apply(&target.row,s.chain,true,target.witness)?;
    }
    require(s.apply(&rows[0],s.chain,true,zero).err()==Some("empty"), "empty undo")?;
    order += 1;
    let forwards = s.encoder.into_driver().calls;
    require(s.state==State::default() && forwards==s.step && s.unseen==s.step, "final")?;
    writeln!(s.trace,"CONTROL {invalid} {bindings} {authority} {order} {forwards} {} {} DENY_ALL",
        s.unseen,s.step*4).unwrap();
    Ok(s.trace)
}

fn main() {
    let mut packet = Vec::new();
    if io::stdin().take(318).read_to_end(&mut packet).is_ok() {
        if let Ok(trace) = replay(&packet) {
            print!("{trace}");
            return;
        }
    }
    println!("REJECT DENY_ALL");
}
