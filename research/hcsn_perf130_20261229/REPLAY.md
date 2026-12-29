# 可复算范围和正式路径

这里的程序可在已检出的固定 robust 源码旁离线运行。它不会下载工作区、改写原仓或自行配置主机。目录变量 T 和 D 分别指当前仓工具目录和研究目录，R 指历史 robust 仓根。Python 3.11 以上，Linux 需要 SQLite、可用的 memfd 封印及跨进程只读访问 /proc/PID/fd。控制端只核验脚本和回放时不依赖 Rust。

## 已执行的离线部分

~~~bash
set -euo pipefail
T="$PWD/tools/hcsn/perf130_20261229"
D="$PWD/research/hcsn_perf130_20261229"
R="$ROBUST"
OUT="$(mktemp -d)"
export TMPDIR="$OUT" OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 RAYON_NUM_THREADS=1
python3 -BS "$T/history.py" "$R" | cmp - "$D/history.json"
python3 -BS "$T/selftest.py" "$R" | cmp - "$D/selftest.json"
python3 -BS "$T/component.py" "$R" > "$OUT/component.json"
python3 -BS "$T/native_pack.py" "$R" > "$OUT/native_probe.py"
sha256sum "$OUT/native_probe.py"
(cd "$OUT" && python3 -BS native_probe.py > native.json)
~~~

历史输入来自 tools 中 pins.json 列出的 110 份固定源文件。完整 Git 仓可再核对下列三点。第一行应得到 ab87d5f02570dba8c1ce3901ff7e3648a93699dc。第二行应为空。第三行可与 upstream.json 的路径比较，顺序可能不同。

~~~bash
H=f564ad396e3142fa306b6a40305c6c24b33f539d
B=f626011b0097156a5a5c59eee661483ea52028b9
git -C "$R" rev-parse "$H:codex-rs"
git -C "$R" diff --name-only "$B" "$H" -- codex-rs
git -C "$R" diff --name-only "$B" "$H"
~~~

原生探针生成脚本 SHA-256 为 891a47637ee2cb90e70af5020290da19c4b24ba7577fdb59b8ff25579a56e5c8，采用独立临时目录、离线 Cargo 缓存和单核编译。native.json 比对 origin、accepted、rejected、agentd 和 reg130_qualified。Cargo.lock 与解析的依赖版本受本地缓存影响。新跑 component.json 只比对文件尺寸、复制隔离、重开次数和组序，重新报告全部计时，禁止期望计时逐字节相同。原生探针只含 Rust 传输和两库形状测试，不生成正式记录。

## 下一阶段优先级

1. 如有原预注册树，先核实 Git 类型为 tree、Rust 子树 ID、签名构建配置、测试清单、限制组和实验顺序。检查同一程序的生成入口是否在收到批次后才启动，运行端不预拿评价标签。若已留存原始批次，先按其本身的提交与驱动重放。原协议材料与以下独立候选的清单不能混用。
2. 仅在启用独立候选时，使用 f564ad 的独立临时工作副本。用下列命令生成单文件覆盖和两端共用目录。指令只在新目录生成文件。运行前记录独立版本号与源码差异。将输出树中唯一的测试 helper 放入这个独立 Git 副本并形成独立本地提交。核对 git diff --name-only f564ad... HEAD -- codex-rs 只有该文件。不要变更原工作区。
3. 锁定原 signedcheck 配置与旧工具链，Cargo 离线缓存、真实 SQLx 环境及同树 CLI 缺一不可。新 profile 必须另外报告。完成整包后再预跑，技术问题保留记录，修订时重新冻结。若参考与候选不是同一可执行程序，停止把它们计入本次比较。

~~~bash
python3 -BS "$T/prepare130.py" stage "$R" "$OUT/candidate"
P="$OUT/candidate/package"
~~~

下列是独立候选构建入口，完整 Cargo 和 Agentd 验证未执行。W 为前述独立、干净、已提交修订的 Git 根，CARGO_TARGET_DIR 为新的 trial130Build。PROFILE 仅含实际使用的 signedcheck 构建配置，禁止传入带访问凭证的 Cargo 配置。LOG 和 XML 分别指干净的 nextest 输出与 JUnit，UNIT 为实际 libtest 文件名。lock 对照旧 478 个执行标识，新增单个 Linux 模板测试，检查 13 个跳过项与 25 份测试程序清单，保存 CLI、测试程序、日志、JUnit、脚本和子树摘要。它无法独立证明 profile 来源和机器身份，还需比对构建记录。

~~~bash
export CARGO_BUILD_JOBS=1 CARGO_NET_OFFLINE=true
cd "$W/codex-rs"
cargo build --profile signedcheck --locked --offline -p codex-cli --bin codex
export HEPTA_COGNITIVE_TEST_CODEX_EXE="$CARGO_TARGET_DIR/signedcheck/codex"
TMPDIR=/dev/shm just test -p codex-hepta-agentd --cargo-profile signedcheck --locked --offline --test-threads 4 --retries 0
PIN="$(python3 -BS "$P/prepare130.py" lock "$W" "$CARGO_TARGET_DIR/signedcheck" "$UNIT" "$XML" "$LOG" "$PROFILE")"
~~~

## 仅供独立获准的三机运行

第三台控制机和两服务机均需安装刚锁定的同一份 package。保留原目录约定，运行机以该测试环境根为基准，Python 位于 scopeEnv19/bin/python，程序位于 trial130Build/signedcheck/{codex,deps/对应测试文件}。评价端 Python 位于 env/bin/python。两端工作目录为 cellPlantCross18/独立批包名，包名须是 3 到 48 位英文字母数字。没有默认目标、地址或连接资料。运行端与评价端必须不同，需由操作人核验实际主机独立性。只通过原 REG96 受控方式给主控提供已配置别名与两个绝对工作根。禁止上传路由。

- controller130.py 的 launch-one 子命令每次只执行一个位置。参数依次是全新且独立的本地日记目录、PIN 和批包名，标准输入沿用原 routes 对象本身，键 AC 与 B。记录先写占位、再写结果。没有预配置连接就不能执行。这一流程尚未运行。
- 两路技术预跑分开进行并检查，确保稳定后才按顺序逐批执行正式组。每个位置在本批内并发，位置之间串行。保留就绪失败与超时。不得用变换标签绕过已发出的开始消息。
- 收齐两端每个标签下 rows.jsonl、charge.json、运行端独立日志和 profile.B、profile.B2、profile.C、profile.end。标识 A 和 S 分别指向两角色各自的本地只读副本。J 指控制机完整日记。使用下列离线命令复核。整个 raw 包保留在获准环境。报告只输出脱敏汇总。

~~~bash
python3 -BS "$P/review130.py" "$J" "$A" "$S" "$PIN" "$PACKAGE" > "$OUT/review.json"
~~~

验收时，结果中的候选时间门只在所有回放、变更拒绝、阶段、模板和配额检查完整后计算。还需人工核实机器、构建来源、每批工作区隔离和不可替换的原始日记。任一缺失保持未通过。即使全部通过，也只适用于该合成压力测试，普通命令行、独立线上评价及原 RSI 仍有单独要求。
