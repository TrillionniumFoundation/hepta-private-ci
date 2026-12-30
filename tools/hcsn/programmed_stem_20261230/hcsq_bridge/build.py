"""Build only the locked HCSQ numerical slice and the repository HCF1 consumer."""
from hashlib import sha1, sha256
from pathlib import Path
import json
import os
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from closed_consumer import run as closed

REF = '025e3b3fd4ab83b703ba1e8a26ee711d2ec8303d'


def require(ok, why='unexpected test result'):
    if not ok:
        raise ValueError(why)


def pinned(upstream):
    lock = json.loads((HERE/'SOURCES.json').read_bytes())
    require(lock['commit'] == REF and len(lock['files']) == 20)
    out = {}
    for rel, pin in lock['files'].items():
        path = Path(rel)
        require(path.parts[0]=='codex-rs' and '..' not in path.parts)
        raw = (upstream/path).read_bytes()
        require(sha256(raw).hexdigest() == pin['sha256'], rel)
        require(sha1(b'blob %d\x00'%len(raw)+raw).hexdigest() == pin['blob'], rel)
        require(path.name not in out)
        out[path.name] = raw.decode()
    return out


def part(source, start, stop):
    i = source.index(start)
    return source[i:source.index(stop, i)]


def item(source, marker):
    # Pinned top-level items, closing brace in column zero.
    return part(source, marker, '\n}')+'\n}\n'


def data(source, marker):
    return item(source, source[source.rindex('#[derive(',0,source.index(marker)):source.index(marker)]+marker)


def stage_reader(work, src):
    """Exact methods plus compile-only type glue. No authorized dispatch methods."""
    def put(name, text):
        path = work/name
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_text(text)
    def manifest(name, deps):
        return '[package]\nname="'+name+'"\nversion="0.1.0"\nedition="2021"\n[dependencies]\n'+deps
    types = 'codex-hepta-types={path="../types"}\n'
    inner = 'codex-hepta-types={path="../../types"}\n'
    put('Cargo.toml', manifest('hcsq-bridge', types+
        'codex-hepta-neuron={path="neuron"}\ncodex-hepta-infer-core={path="core"}\n'
        'serde={version="=1.0.230",features=["derive"]}\nserde_json="=1.0.157"\n'))
    put('core/Cargo.toml', manifest('codex-hepta-infer-core',inner))
    mods = ('neuron_feature','sequence_feature_v3','shared_feature_v2')
    for m in mods:
        put('core/src/'+m+'.rs',src[m+'.rs'])
    put('core/src/lib.rs','#![allow(dead_code)]\n'+''.join('pub mod '+m+';\n' for m in mods)
        +'pub use neuron_feature::*;\n')
    put('neuron/Cargo.toml', manifest('codex-hepta-neuron',inner))
    put('neuron/src/shared_encoder.rs',src['shared_encoder.rs'])
    sparse = src['sparse.rs']
    # No state splitting or split-contract crates in this offline probe.
    sparse = sparse.replace(part(sparse,'use crate::CellStateSplitChildV1;', 'const Q:'),'')
    sparse = sparse.replace(part(sparse,'    /// Project this committed checkpoint',
                                 '    pub(crate) fn activation_q24'),'')
    put('neuron/src/sparse.rs',sparse)
    r, c = src['runtime_types.rs'], src['cell_types.rs']
    # Checkpoint type equality only. No extra kernel, policy or dispatch methods.
    put('neuron/src/lib.rs','''#![allow(dead_code)]
use codex_hepta_types::{Digest32,Generation,StableId};
use std::{fmt,error::Error};
mod sparse; pub use sparse::*;
mod shared_encoder; pub use shared_encoder::*;
pub trait CellKernelV1 { type Checkpoint; }
impl CellKernelV1 for SparseConfig { type Checkpoint = SparseCheckpoint; }
'''+''.join(data(r,k) for k in ('pub struct NeuronCalibrationProfileV1',
        'pub struct NeuronResourceEnvelopeV1','pub struct NeuronRuntimeConfigV1','pub enum NeuronModelError'))
        +item(r,'pub fn canonical_feature_vector_digest_v1(')+item(r,'fn digest_q24_vector(')
        +data(c,'pub struct CellScopeV1')+item(c,'pub struct CellEncodingRequestV1')
        +data(c,'pub struct CellEncodedInputV1')+item(c,'pub trait CellInputEncoderV1')
        +data(c,'pub enum CellExecutionError')+item(c,'impl fmt::Display for CellExecutionError')
        +'impl Error for CellExecutionError {}\n')
    # Original source files are also embedded by include_bytes! for upstream identity.
    for k in ('sequence_reader_runtime_v1','sequence_reader_artifact_v1','sequence_reader_provider_v1',
              'cell_sequence_reader_v1','cell_sequence_input_v1','model_worker_sequence_v3'):
        put('src/'+k+'.rs',src[k+'.rs'])
    p, b = src['sequence_reader_provider_v1.rs'],src['cell_sequence_reader_v1.rs']
    m, v = src['neuron_microbatch.rs'], src['neuron_feature_plan_v2.rs']
    # Data-only proposal. Unreachable error payloads use Infallible, no grant interface.
    put('src/plan.rs','''use super::*;
use std::collections::BTreeSet;
type FinalUseError = std::convert::Infallible;
type NeuronMetricsErrorV1 = std::convert::Infallible;
'''+part(m, 'const MAX_BATCH:', 'impl fmt::Display for NeuronMicrobatchErrorV1')
        +part(m,'/// Exact principal/scope and model generation','    /// Issuer request only')+'}\n'
        +item(m,'fn add_name(')
        +part(v,'#[derive(Clone, Debug)]\npub struct NeuronFeaturePlanV2','    /// An issuer proposal')+'}\n')
    put('src/bind.rs','''type NeuronFeatureControlErrorV2 = std::convert::Infallible;
mod plan; use plan::*;
#[path="cell_sequence_input_v1.rs"] mod input;
'''+data(p,'pub struct SequenceReaderHostConfigV1')+data(p,'pub struct SequenceReaderPlanContextV1')+data(p,'pub enum SequenceProviderErrorV1')
        +part(p, 'pub struct SequenceReaderProviderV1 {', '    /// Form the complete V2 plan')+'}\n'
        +part(b, '#[derive(Clone, Debug, Eq, PartialEq)]\npub struct CellSequenceReadoutV1',
              '    pub(crate) fn validate_prepared')
        +part(b,'    pub fn freeze_cell_plan(','    pub(crate) fn bind_request')
        +part(b,'    fn validate_request(', '\n}\n\npub(crate) struct BoundCellSequenceMaterialV1')+'\n}\n')
    put('src/main.rs',(HERE/'probe.rs').read_text())


def compile_pair(work, upstream):
    src = pinned(upstream)
    lut, info = closed.stage(work, upstream)
    env = dict(os.environ, CARGO_NET_OFFLINE='true', CARGO_TARGET_DIR=str(work/'target'),
               TMPDIR=str(work), RUSTUP_NO_UPDATE_CHECK='1')
    def launch(*cmd, cwd=work, data=b''):
        return subprocess.run(cmd,cwd=cwd,env=env,check=True,input=data,stdout=subprocess.PIPE,
                              timeout=160).stdout
    info['rustc']=launch('rustc','--version').decode().strip()
    for root, dest in [(work,info),(work/'reader',{})]:
        if root != work:
            stage_reader(root, src)
        launch('cargo','build','--offline','--release','--quiet',cwd=root)
        dest['cargo_lock_sha256'] = sha256((root/'Cargo.lock').read_bytes()).hexdigest()
    def consumer(data,*args):
        return launch(str(work/'target/release/closed-consumer'),*args,data=data)
    def probe(cases):
        exe=work/'target/release/hcsq-bridge'
        selected=sha256(exe.read_bytes()).hexdigest()
        raw=launch(str(exe),selected,data=json.dumps(cases,separators=(',',':')).encode())
        return json.loads(raw)
    return probe,dest['cargo_lock_sha256'],(consumer,lut,info)
