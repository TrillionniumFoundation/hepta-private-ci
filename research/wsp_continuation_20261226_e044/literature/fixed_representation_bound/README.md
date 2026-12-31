# Fixed-representation global-value upper bounds

This package contains a conditional finite-DAG proof, an exact synthetic qualification, and read-only structural arithmetic on a pinned user-authorized E6 checkpoint. It does not contain the checkpoint, copied upstream model source, training data, or v6 TRAIN/selection/TEST artifacts.

Start with `METHOD_REVISED.zh.md` for the assumptions and proof, and `RESULT_REPORT.zh.md` for observed results and limitations. The revision explicitly states two necessary premises: finite terminal reward support and the world's total initial mass. `METHOD.zh.md` remains the unchanged document pinned by the original protocol; `SCOPE_CLARIFICATION_RECEIPT.json` links both versions. `PROTOCOL.json` was frozen before the single bounded qualification. `run_once/RESULT.json`, `run_once/EXECUTION_RECEIPT.json`, and `EXEC_COMMAND_RETURN.json` retain the result and actual execution evidence. No qualification was rerun after the explanatory clarification.

The published result uses a complete two-root toy loss support, two explicit primal/dual certificates at each of two occupancy bounds, and exact rational matrix arithmetic. There is no LP/MILP solver, Actor call, random world sampling, weight editing, or fitting. Static zero/rank/pair patterns do not establish full network irreducibility.

## Inputs required for independent reproduction

- Python standard library; the observed run used Python 3.12.16.
- The user-authorized original E6 gzip: 172,222 bytes, SHA-256 `da7e77018f55126fe75cb83b1013ac117b444314228438a1e1abde866b620e3d`.
- The three existing upstream source files listed and pinned in `PROTOCOL.json`: `joint_deploy.py`, `joint_task.py`, `legacy_task.py`. The qualifier reads their bytes and inspects one AST expression; it does not import or execute them.

With those authorized inputs already available, a separate reproduction may invoke:

```sh
python bounded_run.py \
  --protocol PROTOCOL.json \
  --fixture FIXTURE.json \
  --checkpoint /authorized/e6.json.gz \
  --source-root /authorized/frozen-source/source \
  --output-dir reproduction_once
```

The output directory must not already exist. The wrapper enforces CPU 8 seconds, wall 15 seconds, AS 256 MiB, and no retry. This is an instruction for an independently initiated reproduction, not a claim that another run was performed in the present work.

The files in this package are newly authored research code, proof, or derived evidence. Existing model/source ownership and licenses remain unchanged; the package does not relicense or redistribute those inputs. Its recorded authorization scope is private user-requested research. The local `PUBLISH_MAP.json` is an orchestration file and is not part of the published payload.
