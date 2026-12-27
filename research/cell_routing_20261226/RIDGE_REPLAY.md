# 复现四端联合求解

使用[原生工作区](NATIVE_WORKSPACE.md)、[HIA 构建入口](HIA_INTERVAL.md)、[离线工具环境](SDK_STUDENT.md)。从本目录启动。先设置工作目录、原生工程隔离副本、HIA 源、编译器及探针。环境无生产凭证，SDK 使用本地脚本，禁用遥测。独立审计程序需要 NumPy，端点只需标准库。以下本地循环用于重放原来四台设备分别运行的代码。每个 j 的分片由对应端点读取，广播相同的求解结果。终端接收表只取训练行。示例中 $work 必须是空的私有工作目录。

~~~sh
set -eu
umask 077
export CARGO_NET_OFFLINE=true RUSTUP_TOOLCHAIN=1.96.0 RUSTUP_AUTO_INSTALL=0
export OPENAI_AGENTS_DISABLE_TRACING=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
rs="$ISOLATED/codex-rs"
file="$rs/hepta-neuron/examples/ridge_cells.rs"
python3 -B ridge_build.py "$file"
rustfmt --edition 2024 "$file"
(cd "$rs" && cargo clippy --release --no-deps --offline --locked -p codex-hepta-neuron --example ridge_cells -- -D warnings)
(cd "$rs" && cargo build --release --locked --offline -p codex-hepta-neuron --example ridge_cells)
exe="$rs/target/release/examples/ridge_cells"
python3 -B four_hia.py "$HEPTA" "$COMPILER" "$PROBE/hia_residual_probe.py" "$work/lib"
python3 -B ridge_compile.py "$HEPTA" "$COMPILER" "$PROBE/hia_residual_probe.py" "$work/margin"
python3 -B four_input.py "$work/controls"
python3 -B circuit_panel.py "$work/controls" "$work/before"
python3 -B mix_panel.py "$work/controls" "$work/fresh"
folder="$work/fit"
mkdir "$folder"
inputs="$work/controls"
python3 -B -c 'import json,sys;print(json.dumps(json.load(open(sys.argv[1]))["train"]))' "$inputs/input_0.json" > "$folder/train.json"
for j in 0 1 2 3
do
  python3 -B ridge_gram.py "$inputs/input_$j.json" > "$folder/gram_$j.json"
done
python3 -B ridge_solve.py "$folder" "$folder/train.json"
for j in 0 1 2 3
do
  python3 -B ridge_peer.py "$exe" "$work" "$inputs/input_$j.json" "$folder/return.json" "$work/before/new_$j.json" "$work/fresh/mix_$j.json" "$work/ridge_$j.json"
done
python3 -B ridge_audit.py "$inputs" "$folder" "$work" ridge "$work/lib"
python3 -B ridge_sdk.py "$folder/ridge_plans.json" | cmp - ridge_sdk_script.json
python3 -B ridge_margin.py "$work/margin" "$work" ridge "$folder"
for j in 0 1 2 3
do
  python3 -B ridge_overlap.py "$inputs/input_$j.json" "$work/before/new_$j.json" "$work/fresh/mix_$j.json" "$folder/return.json" "$work/ridge_$j.json" "$folder/queries.json" > "$folder/answer_$j.json"
done
python3 -B ridge_refine.py "$work/margin" "$work" ridge "$folder"
python3 -B ridge_sdk.py "$folder/resolved.json" | cmp - ridge_sdk_resolved.json
RIDGE_LIB="$work/margin" FOUR_LIB="$work/lib" python3 -B -m unittest test_ridge test_ridge_margin test_four
~~~

[编译清单](ridge_build.json)给出本次格式化前后源文件和分发产物的摘要。四台机器实际使用同一构建。链接路径或构建环境改变时请另记产物，不要要求读回的汇总计时完全相同。[HIA 汇总](four_build.json)和[复核标记](ridge_margin.json)锁定本次两份目标文件，调用端会校验动态库。两份程序各编译两遍检验一致性。日志、返回时延和回访行号等信息可能敏感，即使只公开摘要也不适用于实际用户数据。

## 实际测量与判断

- [原读出](ridge_build.py)只改动原生离线示例的更新载荷、求解、命名与规则标识，保留原日志和无权限断言。[每端更新与回放](ridge_peer.py)不读评测标签。依据实验使用两种来源的固定表重算，未建立实时多用户撤销服务。
- [离线审计](ridge_audit.py)有全部人工输入和答案，读出所有分片计算集中式浮点和有理数两种对照。所有按位置输出可分别核验。程序只对数据不一致、边界错误或违反舍入界时中止。首次的 clear 为 false，即使 CLI 退出码为 0 也应保留。
- [复核标记](ridge_margin.py)只处理此前形成的数值结果及摘要，所有查询在[应答](ridge_overlap.py)前确定。最终[重算](ridge_refine.py)不读取评测答案。对照最终 results 各条件每个面板的 decisions 与首次 runs 同名面板的 baseline。SDK 的三元组为任务、通过、工具调用，首次审计六元组再附加存在多用、漏用、完全未用工具的题数。
