"""Build a new test target against an exact fixture. Refuse to replace existing files."""
from pathlib import Path
from hashlib import sha256
import os

PIN="67d60bd333cf990ed88b9ddbc49ddf8d1c2600d4"
SOURCE={
    "learning_runtime.rs":"ff35bb6d3ab76df19cdfe801742080fe851b23037843da9072560cdfc4e38102",
    "support/learning_continuation.rs":"85b6ffa205658646281a21fece750dd539f3f7437f0bbb64754fc1bc2e2d99e8",
    "support/learning_fit.rs":"bb62c137a28468c88c76e0602186638f5fb9ace58137beaab4797ae7b3cf079d",
    "support/learning_restart.rs":"335bcdc8b752e6c624ede6adb77c56c18c0489900574dde060b17d3b42b0049c",
    "support/native_capture_observer.rs":"2e639a9fa65a0963eb7247a42554bb5657125d7c50a1fc54e0d984200d6888dc"
}


def once(s,a,b):
    if s.count(a)!=1:
        raise ValueError(a)
    return s.replace(a,b)


def between(s,a,b,x):
    i=s.index(a)
    j=s.index(b,i)
    return s[:i]+x+s[j:]


def target(s):
    s=once(s,'#[path = "support/native_capture_observer.rs"]','#[path = "portfolio/native_capture_observer.rs"]')
    s=s[:s.index("struct Stages")]
    return s+'''#[path = "portfolio/panel_bridge.rs"]
mod panel;
#[path = "portfolio/learning_fit.rs"]
mod learning_fit;
'''


def observer(s):
    s=once(s,"    ExactMatch(&'static str),",'''    ExactMatch(&'static str),
    Panel(String, String, String),''')
    return once(s,"            let evidence = self",'''            if let ObserverMode::Panel(name, action, sent) = &self.mode {
                if output.output.trim() != sent {
                    return Err("unbound four-head commitment".into());
                }
                let value = crate::panel::evaluate(name, action, sent, "run")
                    .map_err(|e| e.to_string())?;
                outcome.observed_at = Some(now);
                outcome.value = Some(value);
                outcome.watermark.terminality = OutcomeTerminalityV1::Terminal;
                outcome.watermark.censoring_reason = None;
            }
            let evidence = self''')


def fit(s):
    s=between(s,"//! A local","use super::*;","//! Two rounds with an external numeric observer on committed panels.\n")
    s=between(s,"enum Scenario {","struct Fit {",'''enum Scenario {
    Portfolio,
}
impl Scenario {
    fn case(self) -> &'static str {
        "learning_fit::portfolio"
    }
}

''')
    s=between(s,"        if self.captures.len() == 2 {","        Ok(\n            if strictly_better",'''        crate::panel::means(&self.captures, read.value, abstain.value)?;
        crate::panel::learned(self.captures.len(), read.value, abstain.value)?;
''')
    s=once(s,"    key: &'static str,\n","")
    s=once(s,"    let physical = responses::mount_sse_once(",'''    assert_eq!(host.original.decision.selected_candidate_id.as_str(), action);
    let commitment = crate::panel::forecast(name, action, "run")?;
    let physical = responses::mount_sse_once(''')
    s=once(s,"ev_output_text_delta(action)","ev_output_text_delta(&commitment)")
    s=once(s,"ev_assistant_message(name, action)","ev_assistant_message(name, &commitment)")
    s=once(s,"observer::ObserverMode::ExactMatch(key)",
           "observer::ObserverMode::Panel(name.to_owned(), action.to_owned(), commitment)")
    s=once(s,"Return this qualification action verbatim: {action}","Return the committed panel for {name} using {action}")
    s=between(s,"    assert_eq!(\n        capture.intent.outcome.value,","    Ok(*capture)",'''    let value = capture.intent.outcome.value.ok_or("missing observed quality")?;
    crate::panel::event(name, action, value)?;
''')
    s=between(s,"fn test_request(scenario: Scenario)", "    request.budget.maximum_dataset_bytes",'''fn test_request(_scenario: Scenario) -> LearningIterationRequestV1 {
    let mut request = fixture::request();
''')
    s=once(s,"paired-exact-score-strict-win-v1","four-head-ce-atan-strict-win-v1")
    s=once(s,"    let key = scenario.first();\n","")
    s=once(s,"8 + 2 * u8::try_from(scenario.probes().len())?","8")
    s=once(s,'        "read",\n        "read",','        "read",')
    s=once(s,'        "abstain",\n        "read",','        "abstain",')
    s=once(s,"        candidate_action,\n        key,","        candidate_action,")
    s=once(s,'"b-parent", "abstain", key','"b-parent", "abstain"')
    s=once(s,"    assert_eq!(action, key);",'''    assert_eq!(action, if update { candidate_action } else { "abstain" });
    persist(&directory.join("action"), action.as_bytes())?;
    crate::panel::save("decision1.json", &serde_json::to_vec(&(update, action))?)?;''')
    s=once(s,"        scenario.first_use_key(),\n","")
    s=s[:s.index("#[tokio::test")]
    return s+'''#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn portfolio() -> TestResult<()> {
    tokio::task::LocalSet::new().run_until(exercise(Scenario::Portfolio)).await
}
'''


def continuation(s):
    s=once(s,"    scenario: Scenario,","    _scenario: Scenario,")
    s=between(s,"    // The source remains","    assert_eq!(\n        lane.drive",'''    assert_eq!(ports.captures.len(), 5);
''')
    s=between(s,"    assert_eq!(parent_action, scenario.first());","    let fitted = ",'''    assert_eq!(std::fs::read(previous.storage.path().join("action"))?, parent_action.as_bytes());
''')
    s=between(s,"    let (hits_read", "    let left = trial",'''    let sensor = &ports.profile.sensor_id;
    crate::panel::means(
        &ports.captures,
        loaded.predict(sensor, &fixture::id("read"))?.value,
        loaded.predict(sensor, &fixture::id("abstain"))?.value,
    )?;
''')
    if s.count("        scenario.second_key(),\n")!=3:
        raise ValueError("second round tasks")
    s=s.replace("        scenario.second_key(),\n","")
    s=between(s,"    let adopted = matches!(scenario,","    ports.evaluation",'''    let adopted = measured == LearningEvaluationDispositionV1::Qualified;
''')
    s=between(s,"    assert_eq!(\n        next.intent.outcome.value","    checkpoint.extend_from_slice",'''    assert_eq!(action, if adopted { proposal } else { parent_action });
    persist(&dir.join("action"), action.as_bytes())?;
    crate::panel::save("decision2.json", &serde_json::to_vec(&(adopted, action))?)?;
''')
    s=once(s,"16 + 4 * scenario.probes().len()","16")
    return s


def restart(s):
    s=between(s,"        assert!(strictly_better(\n            ScoreUse::Recover,","    let first = owner",'''        if strictly_better(ScoreUse::Recover, abstain.value, read.value)? {
            "read"
        } else {
            "abstain"
        }
    };
    assert_eq!(decision.as_bytes(), std::fs::read(here.join("action"))?);
    crate::panel::cold("c-next-use", decision)?;
''')
    s=once(s,"    assert_eq!(action, scenario.final_action());",'''    assert_eq!(action.as_bytes(), std::fs::read(next.join("action"))?);
    crate::panel::cold("c2-next", action)?;''')
    s=once(s,"scenario.final_action().as_bytes()","std::fs::read(second.storage.path().join(\"action\"))?")
    s=once(s,"scenario.first().as_bytes()","std::fs::read(ports.storage.path().join(\"action\"))?")
    return s


def make(source,dest):
    os.umask(0o077)
    fns={"learning_runtime.rs":target,"learning_fit.rs":fit,"learning_continuation.rs":continuation,
         "learning_restart.rs":restart,"native_capture_observer.rs":observer}
    pieces={"portfolio/panel_bridge.rs":Path(__file__).with_name("panel_bridge.rs").read_bytes()}
    for k,sha in SOURCE.items():
        raw=(source/k).read_bytes()
        if sha256(raw).hexdigest()!=sha:
            raise ValueError("exact fixture required "+k)
        name=Path(k).name
        key="portfolio/"+name if "/" in k else "portfolio80.rs"
        pieces[key]=fns[name](raw.decode()).encode()
    for k,raw in pieces.items():
        path=dest/k
        path.parent.mkdir(exist_ok=True,parents=True)
        with path.open("xb") as f:
            f.write(raw)
    return {k:sha256(raw).hexdigest() for k,raw in sorted(pieces.items())}


if __name__=="__main__":
    import sys
    import json
    print(json.dumps(make(Path(sys.argv[1]),Path(sys.argv[2])),sort_keys=True))
