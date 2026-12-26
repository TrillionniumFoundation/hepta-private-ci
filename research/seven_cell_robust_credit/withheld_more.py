"""Generate the same standalone target with zero to three additional paired tasks."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from withheld_bind import generate,interval,once


def extended(tests):
    sources = generate(tests)
    main = "support/withheld_fit.rs"
    nxt = "support/withheld_continuation.rs"
    fit = once(sources[main],"    fn probes(self) -> &'static [&'static str] { &[] }",
               """    fn extra(self) -> usize {
        match std::env::var("HEPTA_TEST_PAIR_COUNT").as_deref() {
            Ok("0") => 0,
            Ok("1") => 1,
            Ok("2") => 2,
            Ok("3") => 3,
            _ => panic!("missing fixed task count"),
        }
    }""")
    fit = interval(fit,"    if !scenario.probes().is_empty()","    request.budget.maximum_dataset_bytes",
                   """    request.budget.maximum_dataset_rows = 10 + 4 * u32::try_from(scenario.extra()).expect("extra");
""")
    fit = once(fit,"scenario.probes().len()","scenario.extra()")
    fit = once(fit,'        _ => return Err("unassigned outcome".into()),',
               """        "extra-0-read" => 8,
        "extra-0-abstain" => 9,
        "extra-1-read" => 10,
        "extra-1-abstain" => 11,
        "extra-2-read" => 12,
        "extra-2-abstain" => 13,
        _ => return Err("unassigned outcome".into()),""")
    sources[main] = fit
    cont = sources[nxt].replace("scenario.probes().len()","scenario.extra()")
    cont = once(cont,"    assert_eq!(ports.captures.len(),",
                """    for i in 0..scenario.extra() {
        commit(5+u8::try_from(i)?, "read", Some("abstain"))?;
        for action in ["read","abstain"] {
            let name = format!("extra-{i}-{action}");
            ports.captures.push(trial(host, control, server, &name, action).await?);
        }
    }
    assert_eq!(ports.captures.len(),""")
    sources[nxt] = cont
    return sources


if __name__=="__main__":
    dest = Path(sys.argv[1])
    files = extended(dest)
    for name in files:
        if (dest/name).exists():
            raise FileExistsError(name)
    for name,content in files.items():
        with (dest/name).open("xb") as handle:
            handle.write(content.encode())
    print(json.dumps({k:sha256(v.encode()).hexdigest() for k,v in files.items()},sort_keys=True))
