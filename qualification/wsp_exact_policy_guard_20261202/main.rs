//! Qualification driver. The outer owner pins the complete carrier SHA256.
//! Header identities are checked against explicit caller expectations; this
//! standalone driver is not an authenticated MCP transaction or adoption gate.
mod policy_guard;
mod wide_dyadic;
use policy_guard::Action;
use policy_guard::Edge;
use policy_guard::Node;
use std::fs::File;
use std::fs::OpenOptions;
use std::io::BufWriter;
use std::io::Read;
use std::io::Write;
use std::path::Path;
use wide_dyadic::Dyadic;
use wide_dyadic::Limits;
use wide_dyadic::Work;

struct Reader<'a> {
    bytes: &'a [u8],
    offset: usize,
}
impl Reader<'_> {
    fn take(&mut self, n: usize) -> Result<&[u8], String> {
        let end = self.offset.checked_add(n).ok_or("CARRIER_LENGTH")?;
        let b = self
            .bytes
            .get(self.offset..end)
            .ok_or("TRUNCATED_CARRIER")?;
        self.offset = end;
        Ok(b)
    }
    fn byte(&mut self) -> Result<u8, String> {
        Ok(self.take(1)?[0])
    }
    fn u32(&mut self) -> Result<u32, String> {
        Ok(u32::from_le_bytes(self.take(4)?.try_into().unwrap()))
    }
    fn scalar(&mut self, w: &mut Work) -> Result<Dyadic, String> {
        let bits = u64::from_le_bytes(self.take(8)?.try_into().unwrap());
        Dyadic::from_f64_word(bits, w).map_err(|e| format!("{e:?}"))
    }
}
fn hex(b: &[u8]) -> String {
    b.iter().map(|v| format!("{v:02x}")).collect()
}
fn exact(d: &Dyadic) -> String {
    let (negative, exponent, limbs) = d.components();
    format!("{{\"negative\":{negative},\"exponent\":{exponent},\"limbs\":{limbs:?}}}")
}
fn execute(input: &Path, output: &Path, expected: &[String]) -> Result<(), String> {
    const MAX_CARRIER_BYTES: u64 = 16 * 1024 * 1024;
    let file = File::open(input).map_err(|e| e.to_string())?;
    if file.metadata().map_err(|e| e.to_string())?.len() > MAX_CARRIER_BYTES {
        return Err("INPUT_BYTE_LIMIT".into());
    }
    let mut bytes = Vec::new();
    file.take(MAX_CARRIER_BYTES + 1)
        .read_to_end(&mut bytes)
        .map_err(|e| e.to_string())?;
    if bytes.len() as u64 > MAX_CARRIER_BYTES {
        return Err("INPUT_BYTE_LIMIT".into());
    }
    let mut r = Reader {
        bytes: &bytes,
        offset: 0,
    };
    if r.take(8)? != b"HPVG0001" {
        return Err("CARRIER_SCHEMA".into());
    }
    for e in expected {
        if e.len() != 64 || hex(r.take(32)?) != *e {
            return Err("SOURCE_IDENTITY_MISMATCH".into());
        }
    }
    let n = r.u32()? as usize;
    let root = r.u32()? as usize;
    if n == 0 || n > 4096 || root >= n {
        return Err("NODE_BOUND".into());
    }
    let mut work = Work::new(Limits {
        magnitude_bits: 32768,
        absolute_exponent: 32768,
        operation_attempts: 3_000_000,
        limb_iterations: 150_000_000,
    })
    .map_err(|e| format!("{e:?}"))?;
    let mut nodes = Vec::with_capacity(n);
    for _ in 0..n {
        let baseline = r.byte()?;
        let proposal = r.byte()?;
        let count = r.byte()?;
        if count == 0 || count > 6 {
            return Err("ACTION_COUNT_BOUND".into());
        }
        let mut actions = Vec::with_capacity(count as usize);
        for _ in 0..count {
            let id = r.byte()?;
            let terminal = r.scalar(&mut work)?;
            let edges_count = r.byte()?;
            if edges_count > 8 {
                return Err("EDGE_COUNT_BOUND".into());
            }
            let mut edges = Vec::with_capacity(edges_count as usize);
            for _ in 0..edges_count {
                edges.push(Edge {
                    child: r.u32()? as usize,
                    weight: r.scalar(&mut work)?,
                    fee: r.scalar(&mut work)?,
                });
            }
            actions.push(Action {
                id,
                terminal,
                edges,
            });
        }
        nodes.push(Node {
            baseline,
            proposal,
            actions,
        });
    }
    if r.offset != bytes.len() {
        return Err("TRAILING_CARRIER_BYTES".into());
    }
    let report = policy_guard::run(&nodes, root, &mut work)?;
    // All parsing/arithmetic must succeed before any output file is created.
    let f = OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(output)
        .map_err(|e| e.to_string())?;
    let mut f = BufWriter::new(f);
    for (i, node) in nodes.iter().enumerate() {
        let values = [
            &report.baseline[i],
            &report.proposal[i],
            &report.guarded[i],
            &report.improved[i],
            &report.optimal[i],
        ];
        let values = values
            .iter()
            .map(|v| exact(v))
            .collect::<Vec<_>>()
            .join(",");
        let q = report.baseline_q[i]
            .iter()
            .map(exact)
            .collect::<Vec<_>>()
            .join(",");
        writeln!(f,"{{\"node\":{i},\"action_ids\":{:?},\"baseline\":{},\"proposal\":{},\"guard\":{},\"greedy\":{},\"oracle\":{},\"values\":[{values}],\"baseline_q\":[{q}],\"guard_advantage\":{},\"guard_occupancy\":{}}}",
            node.actions.iter().map(|a|a.id).collect::<Vec<_>>(),node.baseline,node.proposal,
            report.guarded_actions[i],report.improved_actions[i],report.optimal_actions[i],
            exact(&report.guard_advantages[i]),exact(&report.guard_occupancies[i])).map_err(|e|e.to_string())?;
    }
    f.flush().map_err(|e| e.to_string())?;
    f.get_ref().sync_all().map_err(|e| e.to_string())?;
    println!("{{\"schema\":\"hepta-exact-policy-guard-qualification-v1\",\"complete\":true,\"nodes\":{n},\"root\":{root},\"performance_difference\":{},\"operations\":{},\"limb_iterations\":{},\"assumption\":\"GIVEN_FINITE_NONNEGATIVE_WEIGHTED_DAG\",\"normalization_required\":false,\"weights_modified\":false,\"production_authority\":false}}",
        exact(&report.weighted_advantage_sum),work.operations_attempted,work.limb_iterations_attempted);
    Ok(())
}
fn main() {
    let a = std::env::args().collect::<Vec<_>>();
    if a.len() != 6 {
        eprintln!("input output graph_sha baseline_policy_sha proposal_policy_sha required");
        std::process::exit(2);
    }
    if let Err(e) = execute(Path::new(&a[1]), Path::new(&a[2]), &a[3..6]) {
        eprintln!("{e}");
        std::process::exit(1);
    }
}
