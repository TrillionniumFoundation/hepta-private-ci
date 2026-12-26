"""Create a separate integration target in a disposable, pinned Agentd copy."""
from hashlib import sha256
from pathlib import Path
import json
import sys

HERE = Path(__file__).resolve().parent
PINS = {"learning_runtime.rs":"ff35bb6d3ab76df19cdfe801742080fe851b23037843da9072560cdfc4e38102",
        "support/learning_fit.rs":"20bba703af57da57d7cb0d3c2f0a8fa62f0fb3d92c714ff13c22499d01e28312",
        "support/learning_continuation.rs":"a0f9c641f08bdde37e7131d6ce410e87f9a0469927b3578af219930bab8a3471",
        "support/learning_restart.rs":"335bcdc8b752e6c624ede6adb77c56c18c0489900574dde060b17d3b42b0049c",
        "support/native_capture_observer.rs":"fd2e741cad0cce61656a2897168b5379f760912a23c30c58a20fdf15e6861057"}


def interval(x,start,end,replacement):
    i = x.index(start)
    return x[:i]+replacement+x[x.index(end,i+1):]


def once(x,a,b):
    if x.count(a)!=1:
        raise ValueError(a)
    return x.replace(a,b)


def generate(tests):
    def read(name):
        value = (tests/name).read_bytes()
        if sha256(value).hexdigest()!=PINS[name]:
            raise ValueError(name)
        return value.decode()
    root = read("learning_runtime.rs").split("struct Stages {")[0]
    root = once(root,"native_capture_observer.rs","withheld_observer.rs")
    root += '#[path = "support/withheld_fit.rs"]\nmod learning_fit;\n'
    watcher = once(read("support/native_capture_observer.rs"),
                   "quarterly-net-relative-to-skip-div-2048-v1","withheld-paired-binary-v1")
    fit = read("support/learning_fit.rs")
    fit = fit[fit.index("use super::*;"):]
    fit = interval(fit,"#[derive(Clone, Copy, PartialEq, Eq)]","struct Fit {",
                   """#[derive(Clone, Copy)]
enum Scenario { Stable, Held }
impl Scenario {
    fn probes(self) -> &'static [&'static str] { &[] }
    fn case(self) -> &'static str { "learning_fit::withheld" }
}

""")
    fit = interval(fit,"        if self.captures.len() == 2 {","        Ok(\n            if strictly_better",
                   """        if self.captures.len() == 2 {
            assert_eq!(read.value, self.captures[0].intent.outcome.value.ok_or("positive")?);
            assert_eq!(abstain.value, self.captures[1].intent.outcome.value.ok_or("negative")?);
        }
""")
    fit = interval(fit,"async fn trial(","async fn observed_trial(",(HERE/"withheld_trial.rs").read_text()+"\n")
    fit = once(fit,"learning_continuation.rs","withheld_continuation.rs")
    fit = once(fit,"learning_restart.rs","withheld_restart.rs")
    fit = once(fit,"    let key = scenario.first();\n","")
    fit = interval(fit,"    let a1 = trial(","    let mut request = test_request(scenario);",
                   """    commit(0, "read", Some("abstain"))?;
    let a1 = trial(&mut host, &mut control, &server, "capture-first", "read").await?;
    let a2 = trial(&mut host, &mut control, &server, "a-abstain", "abstain").await?;
""")
    fit = interval(fit,"    let b1 = trial(","    assert!(window.read_back(&b2",
                   """    let (move_a, move_b) = window.actions();
    commit(1, move_a.as_str(), Some(move_b.as_str()))?;
    let b1 = trial(&mut host, &mut control, &server, "b-proposal", candidate_action).await?;
    let b2 = trial(&mut host, &mut control, &server, "b-parent", "abstain").await?;
""")
    fit = interval(fit,"    assert_eq!(action, key);","    let mut checkpoint = selected.clone();",
                   """    assert_eq!(action, if update { candidate_action } else { "abstain" });
    commit(2, action, None)?;
    let c = trial(&mut host, &mut control, &server, "c-next-use", action).await?;
""")
    fit = fit.split("#[tokio::test(")[0]+"""#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn withheld() -> TestResult<()> {
    tokio::task::LocalSet::new().run_until(exercise(Scenario::Held)).await
}
"""
    fit = once(fit,"        return Ok(expected);",'        return Err("numeric observer required".into());')
    nxt = read("support/learning_continuation.rs")
    nxt = interval(nxt,"    // The source remains the previous C.","    assert_eq!(ports.captures.len()",
                   "    // Prior paired experience is available only after the first use.\n")
    nxt = interval(nxt,"    assert_eq!(parent_action, scenario.first());","    let fitted = ports.fitted","")
    nxt = interval(nxt,"    let (hits_read, n_read, hits_skip, n_skip)","    let window = if",
                   """    let mut correct = [0i64; 2];
    let mut totals = [0i64; 2];
    for item in &ports.captures {
        let i = if item.binding.observation.output_digest == Digest32::of_bytes(b"read") {
            1
        } else {
            assert_eq!(item.binding.observation.output_digest, Digest32::of_bytes(b"abstain"));
            0
        };
        totals[i] += 1;
        correct[i] += i64::from(item.intent.outcome.value == Some(FixedQ32::ONE));
    }
    for (i, a) in ["abstain", "read"].iter().enumerate() {
        let score = loaded.predict(&ports.profile.sensor_id, &fixture::id(a))?.value;
        assert!(totals[i]>0);
        assert_eq!(score.raw(), (correct[i]*FixedQ32::ONE.raw()+totals[i]/2)/totals[i]);
    }
""")
    nxt = interval(nxt,"    let left = trial(","    let measured = if",
                   """    let (a,b) = window.actions();
    commit(3, a.as_str(), Some(b.as_str()))?;
    let left = trial(host, control, server, "b2-proposal", proposal).await?;
    let right = trial(host, control, server, "b2-parent", parent_action).await?;
""")
    nxt = interval(nxt,"    let adopted = matches!","    let decision = window.read_back",
                   "    let adopted = measured == LearningEvaluationDispositionV1::Qualified;\n")
    nxt = interval(nxt,"    let next = trial(","    checkpoint.extend_from_slice(next.append",
                   """    commit(4, action, None)?;
    let next = trial(host, control, server, "c2-next", action).await?;
""")
    boot = read("support/learning_restart.rs")
    boot = once(boot,'    assert_eq!(decision, scenario.first());','    assert!(matches!(decision, "read" | "abstain"));')
    boot = once(boot,'    assert_eq!(action, scenario.final_action());','    assert!(matches!(action, "read" | "abstain"));')
    boot = once(boot,"        .env(CONTROL, control)","        .env(CONTROL, control)\n        .env_remove(\"HEPTA_TEST_DELAYED_SCORE\")")
    boot = boot.split("    assert!(child.success());")[0]+"""    assert!(child.success());
    let first = std::fs::read_to_string(ports.storage.path().join("readback"))?;
    let last = std::fs::read_to_string(second.storage.path().join("readback"))?;
    assert_eq!(exchange([4, 0, bit(&first)?, bit(&last)?])?, 2);
    Ok(())
}
"""
    return {"withheld.rs":root,"support/withheld_observer.rs":watcher,"support/withheld_fit.rs":fit,
            "support/withheld_continuation.rs":nxt,"support/withheld_restart.rs":boot}


if __name__=="__main__":
    tests = Path(sys.argv[1])
    files = generate(tests)
    for rel in files:
        if (tests/rel).exists():
            raise FileExistsError(rel)
    for rel,value in files.items():
        with (tests/rel).open("xb") as f:
            f.write(value.encode())
    print(json.dumps({k:sha256(v.encode()).hexdigest() for k,v in files.items()},sort_keys=True))
