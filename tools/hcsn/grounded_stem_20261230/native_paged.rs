// Independent research container. Every embedded manifest stays exactly V1.
use std::cell::RefCell;
use std::fs::File;
use std::io::{self, Read, Write, Seek, SeekFrom};
use std::path::PathBuf;
use digest::Digest32Builder;
use PftParameterShardErrorV1 as Error;
const MAGIC: &[u8] = b"research.hcsn.v1-pages.1\0";
const CAP: u64 = 64 * 1024 * 1024;
const ZERO: Digest32 = Digest32::ZERO;
const LIMIT: u64 = 16 * 1024; // bounded directory, including embedded manifests

fn hash(bytes: &[u8]) -> Digest32 { Digest32::of_bytes(bytes) }
fn range_digest(tag: &[u8], layout: Digest32, a: u64, b: u64) -> Digest32 {
    Digest32::of_parts(&[tag, layout.as_array(), &a.to_be_bytes(), &b.to_be_bytes()])
}

struct Extent { file: PathBuf, offset: u64, start: u64, end: u64 }
struct Overlay { start: u64, data: Vec<u8> }

struct Plan {
    generation: u64, size: u64, layout: Digest32, graph: Digest32,
    base: Digest32, stream: Digest32, paged_root: Digest32, previous: Digest32,
    patch: Digest32, expected: Digest32, leaves: Vec<Digest32>,
    files: Vec<Extent>, edits: Vec<Overlay>,
}

fn word(r: &mut impl Read) -> u64 {
    let mut b = [0u8;8];
    r.read_exact(&mut b).unwrap();
    u64::from_be_bytes(b)
}
fn digest(r: &mut impl Read) -> Digest32 {
    let mut b = [0u8;32];
    r.read_exact(&mut b).unwrap();
    Digest32::from_array(b)
}

// Host-supplied, fixed profile. Neither filenames nor edit instructions come
// from the directory being validated. A read error aborts the entire run.
fn host_plan(paths: impl Iterator<Item=PathBuf>) -> Plan {
    let mut r = io::stdin().lock();
    let generation = word(&mut r);
    let size = word(&mut r);
    assert!(matches!(generation, 1 | 2) && size > 16*CAP && size <= 64*CAP && size % 4 == 0);
    let mut p = Plan {
        generation, size, layout: digest(&mut r), graph: digest(&mut r),
        base: digest(&mut r), stream: digest(&mut r), paged_root: digest(&mut r),
        previous: digest(&mut r), patch: digest(&mut r), expected: digest(&mut r),
        leaves: (0..size.div_ceil(CAP)).map(|_| digest(&mut r)).collect(),
        files: Vec::new(), edits: Vec::new(),
    };
    assert_eq!(generation == 1, p.previous == ZERO);
    assert_eq!(generation == 1, p.patch == ZERO);
    assert_eq!(generation == 1, p.base == p.stream);
    let mut start = 0u64;
    for file in paths {
        let offset = word(&mut r);
        let length = word(&mut r);
        assert!(length > 0 && length % 4 == 0 && length <= size-start);
        let end = start+length;
        p.files.push(Extent { file, offset, start, end });
        start = end;
    }
    assert_eq!(start, size);
    let mut last = 0;
    if generation == 2 {
        for _ in 0..2 {
            let start = word(&mut r);
            let length = word(&mut r);
            assert!(start >= last && start < size && start % 4 == 0);
            assert!(length > 0 && length <= 16384 && length % 4 == 0 && length <= size-start);
            let mut data = vec![0; length as usize];
            r.read_exact(&mut data).unwrap();
            p.edits.push(Overlay { start, data });
            last = start+length;
        }
    }
    assert_eq!(r.read(&mut [0;1]).unwrap(), 0);
    p
}

struct Page { start: u64, end: u64, job: PftBoundaryBindingV1, shards: Vec<PftParameterShardV1> }
impl Page {
    fn specs(&self) -> Vec<PftParameterShardSpecV1> {
        self.shards.iter().map(|s| s.spec.clone()).collect()
    }
}
impl Plan {
    fn header(&self) -> Vec<u8> {
        let mut h = MAGIC.to_vec();
        for n in [self.generation, self.size, self.leaves.len() as u64,
                  self.leaves.len().div_ceil(16) as u64] {
            h.extend(n.to_be_bytes());
        }
        for d in [self.layout, self.graph, self.base, self.stream,
                  self.paged_root, self.previous, self.patch] {
            h.extend(d.as_array());
        }
        h
    }

    fn page(&self, lo: usize, hi: usize) -> Page {
        let start = lo as u64 * CAP;
        let end = (hi as u64 * CAP).min(self.size);
        let job = PftBoundaryBindingV1 {
            operation_id: StableId::new(format!("local.page.{lo}")).unwrap(),
            graph_digest: self.graph, base_checkpoint_digest: self.base,
            variable_layout_digest: range_digest(b"page", self.layout, start, end),
            target_generation: Generation::new(self.generation).unwrap(),
            logical_owners: (hi-lo) as u32, trainable_parameters: (end-start)/4,
            request_digest: ZERO, training_code_digest: ZERO, runtime_tuple_digest: ZERO,
            variable_metric_digest: ZERO, residual_metric_digest: ZERO, batch_measure_digest: ZERO,
            dataset_digest: ZERO, boundary_digest: ZERO, outer_step_budget: 0,
        };
        let shards = (lo..hi).map(|i| {
            let a = i as u64*CAP;
            let b = (a+CAP).min(end);
            PftParameterShardV1 {
                spec: PftParameterShardSpecV1 {
                    owner: (i-lo) as u32, parameters: (b-a)/4,
                    encoding: PftParameterEncodingV1::Float32LittleEndian,
                    layout_digest: range_digest(b"extent", self.layout, a, b),
                },
                bytes_digest: self.leaves[i],
            }
        }).collect();
        Page { start, end, job, shards }
    }

    fn pages(&self) -> Vec<Page> {
        let n = self.leaves.len();
        let k = n.div_ceil(16);
        (0..k).map(|j| self.page(j*n/k, (j+1)*n/k)).collect()
    }
}

fn encode(plan: &Plan, pages: &[Page]) -> Vec<u8> {
    let whole = plan.page(0, plan.leaves.len());
    assert_eq!(encode_pft_parameter_shards_v1(&whole.job, &whole.shards), Err(Error::BindingMismatch));
    let mut wire = plan.header();
    for page in pages {
        let m = encode_pft_parameter_shards_v1(&page.job, &page.shards).unwrap();
        for n in [page.start, page.end, m.len() as u64] {
            wire.extend(n.to_be_bytes());
        }
        wire.extend(m);
    }
    assert!(wire.len() as u64 <= LIMIT);
    assert_eq!(hash(&wire), plan.expected);
    wire
}

// All counts and ranges are derived from a pre-admitted host plan. We never
// allocate a buffer using a length from the received catalog.
fn decode<'a>(plan: &Plan, pages: &[Page], wire: &'a [u8], pin: Digest32)
    -> Result<Vec<&'a [u8]>, &'static str>
{
    let h = plan.header();
    let mut cursor = wire.strip_prefix(h.as_slice()).ok_or("header")?;
    let mut end = 0u64;
    let mut parts = Vec::new();
    for page in pages {
        let entry = cursor.get(..24).ok_or("entry")?;
        let mut r = entry;
        if word(&mut r) != end || end != page.start || word(&mut r) != page.end {
            return Err("range");
        }
        let len = usize::try_from(word(&mut r)).map_err(|_| "size")?;
        let rest = &cursor[24..];
        let manifest = rest.get(..len).ok_or("size")?;
        let decoded = decode_pft_parameter_shards_v1(&page.job, &page.specs(), manifest)
            .map_err(|_| "V1")?;
        if decoded != page.shards { return Err("leaves"); }
        parts.push(manifest);
        cursor = &rest[len..];
        end = page.end;
    }
    if !cursor.is_empty() || end != plan.size { return Err("coverage"); }
    if hash(wire) != pin { return Err("root"); }
    Ok(parts)
}

// Each logical owner presents one bounded reader to the upstream verifier.
// Read only the intersecting NPY payloads, patch in verifier scratch space,
// and measure the full stream in the order in which V1 actually reads it.
struct Segment<'a> {
    plan: &'a Plan, index: usize, pos: u64, end: u64, open: Option<File>,
    full: &'a RefCell<Digest32Builder>, flip: bool,
}
impl Read for Segment<'_> {
    fn read(&mut self, buf: &mut [u8]) -> io::Result<usize> {
        if self.pos == self.end || buf.is_empty() { return Ok(0); }
        let src = &self.plan.files[self.index];
        if self.open.is_none() {
            let mut f = File::open(&src.file)?;
            f.seek(SeekFrom::Start(src.offset + (self.pos-src.start)))?;
            self.open = Some(f);
        }
        let n = buf.len().min((src.end.min(self.end)-self.pos) as usize);
        self.open.as_mut().unwrap().read_exact(&mut buf[..n])?;
        let stop = self.pos + n as u64;
        for e in &self.plan.edits {
            let a = e.start.max(self.pos);
            let b = (e.start + e.data.len() as u64).min(stop);
            if a < b {
                buf[(a-self.pos) as usize..(b-self.pos) as usize]
                    .copy_from_slice(&e.data[(a-e.start) as usize..(b-e.start) as usize]);
            }
        }
        if self.flip { buf[0] ^= 1; self.flip = false; }
        self.full.borrow_mut().update(&buf[..n]);
        self.pos = stop;
        if self.pos == src.end || self.pos == self.end {
            self.open = None;
            self.index += 1;
        }
        Ok(n)
    }
}

fn inspect(p: &Plan, page: &Page, m: &[u8], h: &RefCell<Digest32Builder>, flip: bool)
    -> Result<Digest32, Error>
{
    let mut segments = (page.start..page.end).step_by(CAP as usize).map(|pos| Segment {
        plan: p, index: p.files.partition_point(|e| e.end <= pos),
        pos, end: (pos+CAP).min(page.end), open: None, full: h,
        flip: flip && pos == page.start,
    }).collect::<Vec<_>>();
    let mut readers = segments.iter_mut().enumerate().map(|(i, reader)| {
        PftParameterShardReaderV1 { owner: i as u32, reader }
    }).collect::<Vec<_>>();
    let v = verify_pft_parameter_shards_v1(&page.job, &page.specs(), m, &mut readers)?;
    assert_eq!(v.binding(), &page.job);
    assert_eq!(v.shards(), page.shards);
    assert_eq!(v.manifest_digest(), hash(m));
    Ok(v.manifest_digest())
}

fn verify(p: &Plan, pages: &[Page], data: &[u8]) {
    let views = decode(p, pages, data, p.expected).unwrap();
    let reject = |bytes: &[u8], reason| {
        // Ignore the outer pin here to exercise each inner check independently.
        assert_eq!(decode(p, pages, bytes, hash(bytes)).unwrap_err(), reason);
    };
    assert_eq!(decode(p, pages, data, ZERO).unwrap_err(), "root");
    let head = p.header().len();
    for (offset, why) in [(MAGIC.len()+7,"header"), (head-64,"header"),
                          (head+7,"range"), (head+16,"size"),
                          (head+24,"V1"), (head+24+views[0].len()-1,"leaves")] {
        let mut bad = data.to_vec();
        bad[offset] ^= 1;
        reject(&bad,why);
    }
    let mut extra = data.to_vec();
    extra.push(0);
    reject(&extra,"coverage");
    reject(&data[..data.len()-1], "size");
    let boundary = head+24+views[0].len();
    let second = boundary+24+views[1].len();
    let swapped = [&data[..head],&data[boundary..second],&data[head..boundary],&data[second..]].concat();
    reject(&swapped, "range");
    assert_eq!(inspect(p, &pages[0], views[0], &RefCell::default(), true), Err(Error::PayloadMismatch));

    let total = RefCell::default();
    for (page, m) in pages.iter().zip(views) {
        println!("{}", inspect(p, page, m, &total, false).unwrap());
    }
    let stream = total.into_inner().finish();
    assert_eq!(stream, p.stream);
    println!("{stream}");
}

fn main() {
    let mut args = std::env::args_os().skip(1);
    let mode = args.next().unwrap();
    let path = args.next().unwrap();
    let plan = host_plan(args.map(PathBuf::from));
    let pages = plan.pages();
    if mode == "write" {
        let data = encode(&plan, &pages);
        File::create_new(path).unwrap().write_all(&data).unwrap();
    } else {
        assert_eq!(mode, "read");
        let mut data = Vec::new();
        File::open(path).unwrap().take(LIMIT+1).read_to_end(&mut data).unwrap();
        assert!(data.len() as u64 <= LIMIT);
        verify(&plan, &pages, &data);
    }
}
