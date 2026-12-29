"""Build two ordinary starts with an archived owner outcome and a score-conditioned physical switch."""
from pathlib import Path
from unittest.mock import patch
from hashlib import sha256
import sys,json
from series import HERE,sha,SCRIPT,PLAN,read
from score import SOURCE
import model
sys.path.insert(0,str(HERE.parent/'p'))
import run as base
from run import dual,subs,update,KEYS
from dual import driver,rep
ACTOR='int02_hia_ett'
original=base.rust
labels=json.loads((HERE/'SERIES.json').read_bytes())
assert labels['source']==SOURCE and labels['plan']==PLAN and labels['score_source']==SCRIPT
def here(name):return (HERE/name).read_text()

def rust(roots):
    with patch.object(base,'ACTOR',ACTOR):t=original(roots).decode()
    t=rep(t,'                let exact = &output.output == reference;', '            let evidence = self', '''                if &output.output!=reference {
                    return Err("physical mismatch, no task score".to_owned());
                }
                let ix=match episode.as_str(){
                    crate::record::RUN=>0,crate::record::NEXT=>1,_=>return Err("wrong owner".to_owned())
                };
                let (profile,utility)=crate::labels::score(ix,&output.output).map_err(|e|e.to_string())?;
                outcome.unit_profile_digest=profile;
                outcome.observed_at=Some(now);
                outcome.watermark.terminality=OutcomeTerminalityV1::Terminal;
                outcome.watermark.censoring_reason=None;
                outcome.value=Some(utility);
            }
''')
    t=subs(t,
        ('let value: serde_json::Value = serde_json::from_slice(&std::fs::read(root.join("reference.json"))?)?;',
         'let value:serde_json::Value=serde_json::from_str(&std::env::var("INT02_FROZEN")?)?;'),
        ('    let mut actual=Vec::new();','    let mut actual=Vec::new();\n    let mut confirmed=None;'),
        ('        assert_eq!(observed["weights"],scheduled["weights"]);','''        if index==0 {
            assert_eq!(observed["weights"],scheduled["weights"]);
            assert_eq!(observed["heads"],scheduled["heads"]);
        } else {
            labels::check_child(confirmed.ok_or("unconfirmed first")?,&scheduled,&observed)?;
        }'''),
        ('        assert_eq!(value.value, Some(FixedQ32::ONE));','''        let (profile,utility)=labels::score(index,&result.output.output)?;
        assert_eq!(value.unit_profile_digest,profile);
        assert_eq!(value.value,Some(utility));'''),
        ('        let ack = format!("ACK {}", append.event_digest);','''        let signed=value.value.ok_or("terminal score")?;
        if index==0{confirmed=Some(signed);}
        let ack = format!("ACK {} {}",append.event_digest,signed.raw());'''),
        ('        assert_eq!(o.value,Some(FixedQ32::ONE));','''        assert_eq!(o.unit_profile_digest,crate::labels::profile(i)?);
        let (_,reference)=crate::fixture(i)?;
        assert_eq!(o.value,Some(crate::labels::score(i,&reference)?.1));
        assert_eq!(response,Digest32::of_bytes(reference.as_bytes()));'''),
        ('        let mut bytes=b"fixture.numeric-match-only.v1\\0".to_vec();','''        let mut bytes=b"fixture.ett-brier.v1\\0".to_vec();
        bytes.extend_from_slice(o.unit_profile_digest.as_array());'''))
    module=subs(here('labels.rs'),('@SOURCE@',SOURCE),('@PLAN@',PLAN),
        ('@BITS@',json.dumps([r['bits'] for r in labels['rows']])),
        ('@PROOFS@',json.dumps([r['commitment'] for r in labels['rows']])))
    return (t+'\n'+module).encode()

def bridge():
    import inspect
    code=inspect.getsource(driver.job)
    code=subs(code,("    p=HERE/(size+'.json')","    p=QDIR/(size+'.json')"),
        ("        assert [req['weights'],req['heads']]==[ans['weights'],ans['heads']]==ids[index]",
         """        assert [req['weights'],req['heads']]==ids[index]
        if index==0:assert [ans['weights'],ans['heads']]==ids[index]
        else:
            option=data['bank'][sum(LABELS['rows'][0]['bits'])]
            assert [ans['weights'],ans['heads']]==[option['weights_sha256'],option['seven_heads_sha256']]"""),
        ("        assert ans['alternate_q24']!=ans['scores_q24'][8]",
         "        assert (ans['alternate_q24']!=ans['scores_q24'][8])==(index==1)"))
    def job(*args,**kwargs):
        site=dict(vars(driver),QDIR=HERE,LABELS=labels)
        exec(compile(code,'ett_job','exec'),site)
        return site['job'](*args,**kwargs)
    return job

def build(roots,repo,assets,size,library,so):
    fixture=json.loads((HERE/(size+'.json')).read_bytes())
    k=sum(labels['rows'][0]['bits'])
    pin=fixture['bank'][k]['patch_sha256']
    with patch.object(dual,'worker',model.construct),patch.object(driver,'job',bridge()),\
         patch.object(base,'ACTOR',ACTOR),patch.object(base,'rust',rust):
        raw,meta=base.build(roots,repo,assets,size,library,so)
    updated=dict(meta,patch=pin,series=sha((HERE/'SERIES.json').read_bytes()),plan=PLAN)
    t=subs(raw.decode(),('MODEL_META='+repr(meta),'MODEL_META='+repr(updated)),
        ("    with (work/'reference.json').open('xb') as f:f.write(REFERENCE)",
         "    env['INT02_FROZEN']=REFERENCE.decode()"),
        ("'events','hia_sha','applied'","'events','hia_sha','applied','acknowledged','selected'"),
        ("b'fixture.numeric-match-only.v1\\0'+b''.join(h(row[k]) for k in keys)",
         "b'fixture.ett-brier.v1\\0'+h(LABELS['rows'][i]['commitment'])+b''.join(h(row[k]) for k in keys)"),
        ("row['value_q32']==1<<32","row['value_q32']==points(i)"),
        ("def collect_credit(work,rc):","LABELS="+repr(labels)+"\n"+here('accept.in')+"\ndef collect_credit(work,rc):"),
        ('            cold=collect_credit(Path(tmp),proc.returncode)','''            cold=collect_credit(Path(tmp),proc.returncode)
            if not proc.returncode:validate_result(numerical,cold)'''))
    compile(t,'wrapper','exec')
    return t.encode(),updated
if __name__=='__main__':
    p=update.arguments()
    for k in ('repo','assets','so','source'):p.add_argument(k,type=Path)
    p.add_argument('size',choices=['0.1B','0.5B','1B'])
    for k in ('library','rust','job'):p.add_argument('--'+k,type=Path)
    a=p.parse_args()
    assert read(a.source)==labels
    roots={k:getattr(a,k) for k in KEYS}
    if a.rust:
        with a.rust.open('xb') as out:out.write(rust(roots))
    source=a.library.read_text() if a.library else 'libs=[Path(os.environ["HCSN_NUMERIC_LIB"]).resolve(strict=True)]'
    raw,meta=build(roots,a.repo,a.assets,a.size,source,a.so.read_bytes())
    if a.job:
        with a.job.open('xb') as out:out.write(raw)
    print(json.dumps(dict(details=meta,job_sha256=sha256(raw).hexdigest(),bytes=len(raw)),sort_keys=True))
