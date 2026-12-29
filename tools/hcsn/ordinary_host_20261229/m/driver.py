"""Rebind the paired synthetic driver to a full CPU HCSN process in test-only scope."""
from hashlib import sha256
from pathlib import Path
import argparse,base64,json,sys,zlib,lzma
import worker
from reference import SIZES
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'l'))
import update
import localrun
import stack
from update import once,KEYS,port
ACTOR='int02_hcsn_generations'
TARGET='int02_local_parity'

def rust(roots):
    s=localrun.rust(roots).decode()
    old=json.loads((HERE.parent/'l/localrun.json').read_bytes())
    assert sha256(s.encode()).hexdigest()==old['sha256']
    s=s[:s.index('// Illustrative two-state')]+(HERE/'protocol.rs').read_text()+'\n'+s[s.index('async fn paired() ->'):]
    for a,b in [
      ('//! Test-only role. Parity is measured solely against the fixed input contract.',
       '//! Independent numerical reference from the packed per-layer CPU scan.'),
      ('Parity { episode: codex_hepta_types::StableId, word: u8 }',
       'Numerical { episode: codex_hepta_types::StableId, prompt: String, reference: String }'),
      ((HERE.parent/'l/observe.rs').read_text(),(HERE/'observer.rs').read_text()),
      ('let decision = owners::decision(name)?;', '''let mut decision = owners::decision(name)?;
    let phase = match name {
        "capture-first" => 0, "capture-recovery" => 1, _ => return Err("unexpected phase".into())
    };
    let prompt = crate::fixture(phase)?.0;
    decision.support_digest = codex_hepta_types::Digest32::of_bytes(prompt.as_bytes());
    decision.run_snapshot_digest = decision.support_digest;
    decision.completeness.state_digest = decision.support_digest;'''),
      ('    let server = local_server().await?;', '''    let worker = Arc::new(std::sync::Mutex::new(Stem::start()?));
    let server = local_server().await?;'''),
      ('        let flip = index == 1;','        let (prompt, reference) = fixture(index)?;'),
      ('        if flip { host.admit_next().await?; }','        if index == 1 { host.admit_next().await?; }'),
      ('complement: flip','prompt: prompt.clone(), worker: Arc::clone(&worker)'),
      ('request.prompt = TASK.to_owned();','request.prompt = prompt.clone();'),
      ('observer::ObserverMode::Parity { episode: episode.clone(), word: WORD }',
       'observer::ObserverMode::Numerical { episode: episode.clone(), prompt, reference: reference.clone() }'),
      ('assert_eq!(result.output.output, if flip { "ODD" } else { "EVEN" });','assert_eq!(result.output.output, reference);'),
      ('Some(if flip { FixedQ32::ZERO } else { FixedQ32::ONE })','Some(FixedQ32::ONE)'),
      ('    }\n    host.shutdown().await;', '''        let ack = format!("ACK {}", append.event_digest);
        assert_eq!(worker.lock().expect("worker lock").step(&ack)?, "ADVANCED");
    }
    worker.lock().expect("worker lock").finish()?;
    host.shutdown().await;''')]:
        s=once(s,a,b)
    for token in ('Parity','PARITY8','WORD','flip','complement','int02_all_words_and_malformed_input'):
        assert token not in s,token
    return s.encode()

def job(roots,repo,assets,size,library):
    assert size in SIZES
    code=rust(roots)
    p=HERE/(size+'.json')
    numerical,ids=worker.construct(repo,assets,size)
    data=json.loads(p.read_bytes())
    assert data['size']==size and len(data['rows'])==2
    for index,row in enumerate(data['rows']):
        req=json.loads(row['prompt'][5:])
        ans=json.loads(row['record'])
        assert [req['weights'],req['heads']]==[ans['weights'],ans['heads']]==ids[index]
        assert len(req['input_q24'])==32 and len(ans['scores_q24'])==28
        assert ans['generation']==req['generation']==index+1
        assert ans['alternate_q24']!=ans['scores_q24'][8]
    spec=localrun.describe(roots)
    spec.update(bytes=len(code),git_blob=port.blob(code),sha256=sha256(code).hexdigest(),actor=ACTOR)
    spec.pop('pure')
    info=dict(rust=spec,size=size,peer=sha256(numerical).hexdigest(),reference=sha256(p.read_bytes()).hexdigest())
    src=stack.build(roots).decode()
    src=src[:src.index('INFO={')]+'INFO='+repr(spec)+'\nSOURCE='+repr(base64.b64encode(zlib.compress(code,9)).decode())+'\n'+src[src.index('def materialize('):]
    insert=(HERE/'resource.in').read_text()
    assert 'libs=' in library and '__main__' not in library
    insert=insert.replace('# LOCATION',library)
    insert+='\nMODEL_META='+repr(info)+'\n'
    insert+='MODEL=lzma.decompress(base64.b85decode('+repr(base64.b85encode(lzma.compress(numerical)))+'))\n'
    insert+='REFERENCE='+repr(p.read_bytes())+'\n'
    src=once(src,'def local_trial(binary,cli):',insert+'\ndef local_trial(binary,cli):')
    src=once(src,'            proc=subprocess.Popen([sys.executable', '''            prepare_runtime(Path(tmp),env)
            proc=subprocess.Popen([sys.executable''')
    src=once(src,'raw=proc.communicate(timeout=120)[0]','raw=proc.communicate(timeout=480)[0]')
    src=once(src,"        text=raw.decode(errors='replace')",'''            numerical=collect(Path(tmp),proc.returncode)
        text=raw.decode(errors='replace')''')
    src=once(src,"        return dict(exit=proc.returncode or int(not exact),actual_exit=",'''        return dict(numerical=numerical,exit=proc.returncode or int(not exact),actual_exit=''')
    src=once(src,'result=dict(source=CANDIDATE,op=op','result=dict(physical=MODEL_META,source=CANDIDATE,op=op')
    src=once(src,"'driver','replay'","""'model.py','numerical','typed input','arithmetic','model binding','physical',
                'message length','stdin','process','signal','memory','runtime','libraries','NumPy',
                'AssertionError','ValueError','FileNotFoundError','AttributeError','ImportError',
                '409','pipe','READY','test panicked','network','incomplete','RunObserve',
                'driver','replay'""")
    src=once(src,"rust_lines=[] if exact else",'''num_lines=[] if exact else [int(n) for n in re.findall(r'model[.]py", line (\\d+)',text)[:8]],
                    rust_lines=[] if exact else''')
    compile(src,'numerical-host','exec')
    return src.encode(),info

if __name__=='__main__':
    p=update.arguments()
    p.add_argument('repo',type=Path)
    p.add_argument('assets',type=Path)
    p.add_argument('size',choices=SIZES)
    p.add_argument('--library',type=Path)
    p.add_argument('--job',type=Path)
    p.add_argument('--rust',type=Path)
    a=p.parse_args()
    roots={k:getattr(a,k) for k in KEYS}
    if a.rust:
        with a.rust.open('xb') as out:out.write(rust(roots))
    source=a.library.read_text() if a.library else 'libs=[Path(os.environ["HCSN_NUMERIC_LIB"]).resolve(strict=True)]'
    raw,manifest=job(roots,a.repo,a.assets,a.size,source)
    if a.job:
        with a.job.open('xb') as out:out.write(raw)
    print(json.dumps(dict(details=manifest,job_sha256=sha256(raw).hexdigest(),bytes=len(raw)),sort_keys=True))
