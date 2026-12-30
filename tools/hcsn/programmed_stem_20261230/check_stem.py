"""Independent checks for the two-state flow and compact Q24 envelope.

The default uses only NumPy and the Python standard library. Supply --source-root
for SHA-256 verification of the exact upstream sources. With an existing offline
Rust workspace and cache, --rust also runs the real shared encoder owner.
"""
import argparse
from decimal import Decimal as D, localcontext
from fractions import Fraction
from functools import lru_cache
import hashlib
import json
import math
from pathlib import Path
import subprocess
import tempfile

import numpy as np
import stem

REV = "cd79f5edd17f6e50c24c00702c6d1b12644d28ad"
PINS = {
    "codex-rs/hepta-types/src/bounded.rs": "5907602ef8128b3237991e737e2fc687eb5ac9c716505cc7d884eed9523ea2a9",
    "tools/hcsn/direct_stem_20261227/upstream/model.py": "3e9df1af745713b8f974836a91a2ef3c7a95ead66229235cc796e9143de1b8e3",
    "codex-rs/hepta-types/src/digest.rs": "76de22474c4c4c9838bd185c23bad28e7889fa25f918deee6468e946a883abc1",
    "codex-rs/hepta-types/src/identity.rs": "b3a20bdfa31e21380c29b3061a77c9aa552fa0d4ac8a1f7b5f51f2854d31cc9d",
    "codex-rs/hepta-neuron/src/shared_encoder.rs": "95695915cc1c71ae9523d8f521e5ad40aeff450846d1d98d55b314295ab7e886",
    "codex-rs/hepta-neuron/src/runtime_types.rs": "aa749ffba947dc4f48f2fd5d248ceff288befccff75b6a8207d6cedc9f6bc4fb",
}
Q = 1 << 24


def require(ok, msg):
    if not ok:
        raise AssertionError(msg)


def constants():
    # Derive the three coefficients with exact fractions from the source.
    d1 = Fraction(5, 9)
    d2 = (1 + 4*d1)/9
    s = Fraction(2, 3)
    r = (3*d2 - s*d1)/(3-s)
    j = 2*(d2-r)
    k = 1+2*(1-d2)
    w = 3*j/5
    u = (j+6*w)/5
    b = (k/2+u-w)/3
    a = k/4-b-u
    return a/b, u/b, w/b


def channels(x):
    ca, cu, cw = (D(f.numerator)/f.denominator for f in constants())
    z = D(".825") - D(float(x))
    y = max(z, D(0))
    p = (-y).exp()
    c = (1-p)**2*(ca*(2+p)+cu*(3+2*p+p*p))+cw*(y*p**4-(1-p))
    put = (1+3*y)*(-3*y).exp()
    hit = (D(".625")+y/2)*p*p if z >= 0 else 1-D(".375")*(2*z).exp()
    return tuple(min(D(1), max(D(0), v)) for v in (c, put, hit))


def multiply(l, r):
    return [[sum(a*b for a, b in zip(row, col)) for col in zip(*r)] for row in l]


@lru_cache(maxsize=4096)
def operator(x, dt):
    # Matrix exponential by Taylor scaling and squaring. No closed-form
    # divided difference, no dependency on the implementation being checked.
    call, put, hit = channels(x)
    gamma = D(".75")
    gen = [[-gamma, gamma*hit/4, gamma*(3*call+9*put)/16],
           [D(0), -D(".5")-hit, D(".5")],
           [D(0), D(0), D(0)]]
    t = D(float(dt))
    k = 0
    while t > D(".05"):
        k += 1
        t /= 2
    z = [[v*t for v in row] for row in gen]
    result = term = [[D(i == j) for i in range(3)] for j in range(3)]
    for j in range(1, 33):
        term = [[v/j for v in row] for row in multiply(term, z)]
        result = [[a+b for a, b in zip(u, v)] for u, v in zip(result, term)]
    for _ in range(k):
        result = multiply(result, result)
    return result


def decimal_step(x, b, a, dt):
    return tuple(r[0]*b+r[1]*a+r[2] for r in operator(float(x), dt)[:2])


def matrices():
    lo, hi = -1.0, 0.825
    for _ in range(60):
        mid = (lo+hi)/2
        if channels(mid)[2] < D(".25"):
            lo = mid
        else:
            hi = mid
    xvals = [-1., -.5, 0., lo-1e-9, lo, hi, hi+1e-9, math.nextafter(.825, 0.),
             .825, math.nextafter(.825, 1.), 1.]
    times = (0., 1e-15, 1e-9, .01, .125, 1., 2., 31., 100., 1e3, 1e6)
    states = ((0,0), (0,1), (1,0), (1,1), (.375,1), (.123,.451))
    maxerr, maxlimit, n = 0., 0., 0
    for dt in times:
        for x in xvals:
            c, p, h = channels(x)
            eq = D(".5")/(D(".5")+h)
            equilibrium = np.array([float((3*c+9*p+4*h*eq)/16), float(eq)])
            for b, a in states:
                ref = np.asarray([float(v) for v in decimal_step(x, D(b), D(a), dt)])
                actual = np.asarray(stem.advance(x, b, a, dt))
                require(np.min(actual) >= 0 and np.max(actual) <= 1, "state box")
                if not dt:
                    require(tuple(actual) == (b, a), "zero-time identity")
                if dt >= 1e3:
                    maxlimit = max(maxlimit, float(np.max(abs(actual-equilibrium))))
                maxerr = max(maxerr, float(np.max(abs(ref-actual))))
                n += 1
    require(maxerr < 2e-14 and maxlimit < 2e-14, "matrix exponential or equilibrium")
    return {"states_compared": n, "times": times, "drives": xvals,
            "resonance_bracket": [lo, hi], "max_abs_vs_matrix_exp": maxerr,
            "max_abs_vs_equilibrium_from_t1000": maxlimit,
            "exact_coefficients": [str(f) for f in constants()]}


def flow():
    rng = np.random.default_rng(33293)
    size = 4096
    x, y = rng.uniform(-1, 1, (2, size))
    p, q = rng.random((2, 2, size))
    t1, t2 = 0.231, 1.372
    once = np.asarray(stem.advance(x, *p, t1+t2))
    twice = np.asarray(stem.advance(x, *stem.advance(x, *p, t1), t2))
    split = float(np.max(abs(once-twice)))
    require(split < 2e-14, "same-drive semigroup")
    xy = np.asarray(stem.advance(y, *stem.advance(x, *p, t1), t2))
    yx = np.asarray(stem.advance(x, *stem.advance(y, *p, t2), t1))
    delta = float(abs(xy-yx).max())
    require(delta > .01, "order-sensitive control")
    multistep_error = 0.
    for i in range(32):
        initial = (D(p[0, i]), D(p[1, i]))
        intermediate = decimal_step(x[i], *initial, t1)
        target = np.asarray([float(v) for v in decimal_step(y[i], *intermediate, t2)])
        multistep_error = max(multistep_error, float(abs(target-xy[:, i]).max()))
    require(multistep_error < 2e-14, "different drive composition")
    excess, count = 0., 0
    dist = np.max(abs(p-q), axis=0)
    elapsed = 0.
    for dt in (.001, .031, .47, 1., 2.25, 0., 8., 16.):
        drive = rng.uniform(-1, 1, size)
        p = np.asarray(stem.advance(drive, *p, dt))
        q = np.asarray(stem.advance(drive, *q, dt))
        elapsed += dt
        excess = max(excess, float((abs(p-q).max(axis=0)-dist*math.exp(-elapsed/2)).max()))
        count += size
    require(excess < 2e-14, "same drive contraction")
    return {"partition_trials": size, "same_drive_split_max_abs": split,
            "two_drive_matrix_cases": 32, "two_drive_matrix_max_abs": multistep_error,
            "max_order_change": delta, "cumulative_contraction_checks": count,
            "max_contraction_excess": excess}


def independent_output(inp):
    # Derive the scalar log grid independently, including normalization.
    strip = math.pi/6
    h = 2*math.pi*strip / math.log1p(8/(math.cos(strip)*.01))
    n = math.ceil(math.log(16*h/(math.pi*.01*(1-math.exp(-h))))/h)-1
    modes = [i*h for i in range(-n, n+1)]
    mass = [1/math.cosh(m) for m in modes]
    decay = [D(-2*math.exp(2*m)).exp() for m in modes]
    weights = [D(w)/sum(map(D, mass)) for w in mass]
    b, a = [D(".375")]*6, [D(1)]*6
    states = [[D(0)]*len(modes) for _ in range(6)]
    result = []
    for i in range(0, 16, 2):
        u, v = inp[i]/Q, inp[i+1]/Q
        du, dv = ((u-inp[i-2]/Q)/2, (v-inp[i-1]/Q)/2) if i else (0., 0.)
        memory = []
        for j, drive in enumerate((u, v, du, dv, (u+v)/2, (u-v)/2)):
            b[j], a[j] = decimal_step(drive, b[j], a[j], 2.)
            states[j] = [s*d+b[j]*(1-d) for s, d in zip(states[j], decay)]
            memory.append(sum(s*w for s, w in zip(states[j], weights)))
        result.extend(round((z-D(".375"))*4*Q) for z in b)
        result.extend(round((D(".75")-z)*2*Q) for z in a)
        result.extend(round((z-D(".375"))*3*Q) for z in memory)
    return result


def digest(domain, vec):
    code = hashlib.sha256()
    code.update(domain.encode("ascii"))
    code.update(len(vec).to_bytes(8, "big"))
    for item in vec:
        code.update(item.to_bytes(8, "big", signed=True))
    return code.hexdigest()


def envelopes():
    rng = np.random.default_rng(5092)
    raw = [bytes(16), bytes([50]*16), bytes([100]*16), bytes([0, 100]*8),
           bytes([0,100,100,0]*4)]
    raw += [rng.integers(0, 101, 16, dtype=np.uint8).tobytes() for _ in range(15)]
    ds = ("hepta.neuron.shared-encoder.input.q24.v1",
          "hepta.neuron.shared-encoder.feature.q24.v1",
          "hepta.neuron.input-features.q24.v1")
    checked = []
    for i, sample in enumerate(raw):
        gen = 2**64-1 if not i else i
        name = "a"*128 if not i else f"execution:case_{i}.-"
        env = stem.envelope(sample, "a1"*32, gen, name)
        require((env["generation"], env["request_id"], env["encoder_digest"]) ==
                (gen, name, "a1"*32), "metadata identity")
        inp = [round(Fraction((value-50)*Q, 50)) for value in sample]
        out = independent_output(inp)
        require(inp == env["input_features_q24"], "input quantization")
        require(out == env["feature_vector_q24"], "feature quantization")
        require(len(out) == 144 and max(map(abs, out)) <= 8*Q, "runtime bounds")
        expected = [digest(domain, vec) for domain, vec in zip(ds, (inp, out, out))]
        actual = [env[k] for k in ("input_digest", "feature_digest", "neuron_input_digest")]
        require(len(set(actual)) == 3 and expected == actual, "digest framing")
        checked.append(env)
    for n in (1, 512, 4096):
        values = ([-8*Q, 8*Q, 0, -1]*1024)[:n]
        require(digest(ds[0], values) == stem.q24_digest(ds[0], np.asarray(values)), "max width")
    return checked


def rejections():
    def rejects(fn, args):
        try:
            fn(*args)
        except (TypeError, ValueError):
            return True
        return False
    cases = []
    valid = [bytes(16), "a1"*32, 1, "id:test"]
    for i, bad in enumerate(((bytes(15), bytes(17), bytes([101]*16), bytearray(16)),
                             ("0"*64, "A"*64, "a"*63, "z"*64, None),
                             (-1, 0, True, 2**64, 1.5),
                             (None, "", "space here", "a"*129, "x/y", "x\0", "汉", 1))):
        for item in bad:
            args = valid.copy()
            args[i] = item
            cases.append((stem.envelope, args))
    for dt in (-1., math.inf, math.nan, math.nextafter(1e6, math.inf)):
        cases.append((stem.advance, (.2, .3, .5, dt)))
    for x in (np.ones((1, 2)), np.zeros((2, 0, 2)), [[[math.nan]]], [[[math.inf]]],
              [[[-1.000001]]], [[[1.000001]]]):
        cases.append((stem.recurrent, (x,)))
    for x in (np.zeros(4097, np.int64), np.zeros(0, np.int64), [1.5], [8*Q+1],
              [-8*Q-1], [[0]], [True]):
        cases.append((stem.q24_digest, ("test", x)))
    for fn, args in cases:
        require(rejects(fn, args), f"expected rejection by {fn.__name__}")
    return len(cases)


RUST_DRIVER = """
use codex_hepta_neuron::*;
use codex_hepta_types::{Digest32, Generation, StableId};
struct Replay(SharedEncoderOutputV1);
impl SharedEncoderDriver for Replay {
    fn encode(&mut self, _: &SharedEncoderRequestV1)
      -> Result<SharedEncoderOutputV1, SharedEncoderDriverError> { Ok(self.0.clone()) }
}
fn check(id: &str, gen: u64, encoder: &str, input: &[i64], output: &[i64],
         input_id: &str, feature_id: &str, tick_id: &str) {
    let enc: Digest32 = encoder.parse().unwrap();
    let generation = Generation::new(gen).unwrap();
    let request = SharedEncoderRequestV1 {
        request_id: StableId::new(id).unwrap(), encoder_digest: enc, generation,
        input_digest: input_id.parse().unwrap(), input_features_q24: input.to_vec(),
    };
    let expected = SharedEncoderOutputV1 {
        request_id: request.request_id.clone(), encoder_digest: enc, generation,
        input_digest: request.input_digest, feature_digest: feature_id.parse().unwrap(),
        feature_vector_q24: output.to_vec(),
    };
    assert_eq!(canonical_shared_encoder_input_digest_v1(input), request.input_digest);
    assert_eq!(canonical_shared_encoder_feature_digest_v1(output), expected.feature_digest);
    assert_eq!(canonical_feature_vector_digest_v1(output).to_string(), tick_id);
    assert!(Generation::new(0).is_err());
    assert!(StableId::new("x/y").is_err());
    assert!(SharedEncoderOwnerV1::new(Digest32::ZERO, generation, Replay(expected.clone())).is_err());
    let mut owner = SharedEncoderOwnerV1::new(enc, generation, Replay(expected)).unwrap();
    let cells = [StableId::new("cell:left").unwrap(), StableId::new("cell:right").unwrap()];
    let batch = owner.encode_for_cells(&request, &cells).unwrap();
    for cell in &cells { assert_eq!(batch.features_for_cell(cell), Some(output)); }
    assert!(owner.encode_for_cells(&request, &[cells[0].clone(), cells[0].clone()]).is_err());
    let mut wrong = request.clone();
    wrong.input_features_q24[0] ^= 1;
    assert!(owner.encode_for_cells(&wrong, &cells).is_err());
}
fn main() {
"""


def rust_slice(root, scratch):
    """Prepare the pinned modules in isolated temporary crates for offline tests."""
    types, neuron = scratch / "types", scratch / "neuron"
    for folder in (types, neuron):
        (folder / "src").mkdir(parents=True)
        manifest = ('[package]\nname="codex-hepta-' + folder.name +
                    '"\nversion="0.1.0"\nedition="2021"\n[dependencies]\n')
        deps = 'sha2="=0.10.9"\n' if folder == types else 'codex-hepta-types={path="../types"}\n'
        (folder / "Cargo.toml").write_text(manifest + deps)
    for name in ("bounded.rs", "identity.rs", "digest.rs"):
        data = (root / "codex-rs/hepta-types/src" / name).read_bytes()
        (types / "src" / name).write_bytes(data)
    (types / "src/lib.rs").write_text(
        "mod bounded; mod identity; mod digest;\n"
        "pub use bounded::*; pub use identity::*; pub use digest::*;\n"
    )
    current = root / "codex-rs/hepta-neuron/src"
    (neuron / "src/shared_encoder.rs").write_bytes((current / "shared_encoder.rs").read_bytes())
    runtime = (current / "runtime_types.rs").read_text()
    parts = []
    for start in ("pub fn canonical_feature_vector_digest_v1(", "fn digest_q24_vector("):
        pos = runtime.index(start)
        parts.append(runtime[pos:runtime.index("\n}", pos)+2])
    # A type declaration satisfies the unused from_runtime_config constructor.
    # The test exercises SharedEncoderOwnerV1::new directly.
    (neuron / "src/lib.rs").write_text(
        "use codex_hepta_types::{Digest32,Generation};\n"
        "pub struct NeuronRuntimeConfigV1 { pub encoder_digest:Digest32,pub generation:Generation }\n"
        "mod shared_encoder; pub use shared_encoder::*;\n" + "\n".join(parts)
    )
    return {"hepta-neuron": neuron, "hepta-types": types}


def run_rust(root, fixtures, sliced):
    # Compile an isolated caller. Neither the checkout nor its lockfile is changed.
    with tempfile.TemporaryDirectory(prefix="hcsn-envelope-") as temp:
        path = Path(temp)
        (path / "src").mkdir()
        manifest = '[package]\nname="hcsn-stem-check"\nversion="0.1.0"\nedition="2021"\n[dependencies]\n'
        crates = rust_slice(root, path) if sliced else {}
        for package in ("hepta-neuron", "hepta-types"):
            src = json.dumps(str(crates.get(package, root / "codex-rs" / package).resolve()))
            manifest += "codex-" + package + "={path=" + src + "}\n"
        (path / "Cargo.toml").write_text(manifest)
        calls = []
        for env in fixtures:
            args = [json.dumps(env[k]) for k in ("request_id", "generation", "encoder_digest")]
            args += ["&" + json.dumps(env[k]) for k in ("input_features_q24", "feature_vector_q24")]
            args += [json.dumps(env[k]) for k in ("input_digest", "feature_digest", "neuron_input_digest")]
            calls.append("check(" + ",".join(args) + ");")
        (path / "src/main.rs").write_text(RUST_DRIVER + "\n".join(calls) + "\n}\n")
        subprocess.run(["cargo", "run", "--offline", "--quiet"], cwd=path, check=True)
        lock = hashlib.sha256((path / "Cargo.lock").read_bytes()).hexdigest()
        generated = hashlib.sha256((path / "src/main.rs").read_bytes()).hexdigest()
    return {"status": "Rust owner and digest functions checked", "records": len(fixtures),
            "mode": "fixed source subset" if sliced else "workspace crates",
            "lock_sha256": lock, "driver_sha256": generated,
            "rustc": subprocess.check_output(["rustc", "--version"], text=True).strip()}


def run(root=None, rust=False, sliced=False):
    if root is not None:
        for source, saved in PINS.items():
            actual = hashlib.sha256((root / source).read_bytes()).hexdigest()
            require(actual == saved, f"upstream source changed: {source}")
    elif rust or sliced:
        raise ValueError("--rust requires --source-root")
    with localcontext() as ctx:
        ctx.prec = 55
        matrices_result = matrices()
        flow_result = flow()
        out = envelopes()
        bad = rejections()
    return {
        "pinned_commit": REV, "upstream_sha256": PINS, "verified_files": len(PINS) if root else 0,
        "stem_sha256": hashlib.sha256(Path(stem.__file__).read_bytes()).hexdigest(),
        "matrix_exponential": matrices_result, "flow": flow_result,
        "invalid_inputs_rejected": bad, "envelopes": len(out),
        "exact_q24_input_elements": len(out)*16, "exact_q24_output_elements": len(out)*144,
        "independent_digest_matches": len(out)*3,
        "fixture_digest": hashlib.sha256(json.dumps(out, sort_keys=True).encode()).hexdigest(),
        "first_fixture_digests": {k: v for k, v in out[0].items() if k.endswith("_digest")},
        "rust": run_rust(root, out, sliced) if rust or sliced else {"status": "source and wire comparison only"},
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--rust", action="store_true")
    mode.add_argument("--rust-slice", action="store_true")
    args = parser.parse_args()
    print(json.dumps(run(args.source_root, args.rust, args.rust_slice), indent=2, allow_nan=False))
