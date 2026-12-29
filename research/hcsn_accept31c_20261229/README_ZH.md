# U31C 只接收角色封印的 HCSN 编辑入口

**原 442 项保留，新增 5 项，447 项全部通过。** 同一轮执行产生 103 条独立调用记录。17 条 InferenceOnly 和另外 32 条策略、请求、状态错配在读取任何外部父参数或启动编辑器前拒绝。51 份候选经过真实独立 Python 进程计算和 Rust 字节核验，返回隔离制品。没有采纳候选。

## 约束如何生效

- 新的 [hcsn_role_editor.rs](../../tools/hcsn/accept31c_20261229/hcsn_role_editor.rs) 是隔离副本库内的 Linux 模块。公开入口要求 `CellDefinitionV1<CellRoleKernelV1<HcsnEventConfigV1>>` 和同类型的真实文件日志 owner。编辑器实现为模块私有类型。非测试调用者只能经 Ticket::bind 和 propose_bound 进入这一端口。
- Ticket::bind 读取已绑定的角色封印，核实主体、模块、证据所有者隔离、族、角色、模式、定义摘要和零权限。它核对参数包、世代、信用、固定可编辑参数、掩码与预算，读取作用域匹配且没有待处理推理的 owner 快照。该票据保存完整请求与快照，不能复制，一次调用即消耗。
- 提案时重核角色与请求，并比较完整快照，包括检查点、写者世代和修订号。角色变化、传错 owner 或同源前沿下又提交一步均会拒绝。正常重开且状态完全相同可以继续。56 字节合成校准记录用摘要绑定，并从给定前态重新计算第一坐标的全部八个 Q30 量，与已提交状态比较。预检读取静态表与 owner，不打开外部父权重文件。
- 原 `propose_cell_update` 再次执行通用检查。私有端口仅在需要有效改动时才调用父权重加载函数，核对全表和参数摘要，再通过标准输入向固定的独立 Python 进程提交请求。编辑器回传请求摘要、制品摘要、子进程 RSS 和制品。Rust 核对回包、唯一允许的字、幅度、行边界、完整表字节、工作量、费用和无权限声明。即使另一个字遭到改动且重新计算了制品摘要，完整表检查也会拒绝。原 owner 再次一致才会返回。库本身不写候选文件，测试夹具显式保存已核验的返回值。

## 每次调用的证据

[CALLS.csv](CALLS.csv) 直接从原诊断流按行提取，保留顺序。每行依次是固定标记、用例、预期类型、学习器进入次数、夹具文件读取数、端口发起的加载次数、成功启动子进程次数、候选返回数和夹具写入数。夹具文件读取数与端口侧加载计数分开记录。绑定编号沿用 U31B 的 MAP 顺序。模式索引 0 到 3 依次表示 InferenceOnly、OutcomeProposal、OnlineConstrained、BatchCandidate。

| 用例 | 调用 | 学习器 | 父表文件读取 | 进程启动 | 返回候选 | 夹具写入 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| InferenceOnly | 17 | 0 | 0 | 0 | 0 | 0 |
| 其他错配 | 32 | 0 | 0 | 0 | 0 | 0 |
| 允许的 3 种模式各 17 组 | 51 | 51 | 51 | 51 | 51 | 51 |
| 已满足目标 | 1 | 1 | 0 | 0 | 0 | 0 |
| 外部父表内容错误 | 1 | 1 | 1 | 0 | 0 | 0 |
| 实际费用超预算 | 1 | 1 | 1 | 1 | 0 | 0 |
| 合计 | 103 | 54 | 53 | 52 | 51 | 51 |

32 个额外拒绝包括 6 个策略声明、17 个错传请求、3 个失效或错配的角色封印、3 个错误 owner、2 个校准数据错误和 1 个同前沿下状态变化。表中仅计新增 U31C 路径。保留的 U31B 测试也在此次执行中运行，其内部计数未加入本表。费用超限是在进程返回后检查，代表拒绝超额结果，并不具备操作系统级强制截止能力。无改动目标返回 NoUpdate。

[TYPECHECK.json](TYPECHECK.json) 来自同一已构建库上的四个仅生成元数据的编译检查。绑定定义通过。未绑定定义产生 E0308，直接引用私有端口产生 E0603，同一票据二次使用产生 E0382。测试保留了 U31B 旧入口无封印仍派发到受保护学习器的反例。

## 覆盖边界

- **旧通用 API 仍接受未绑定定义**，外部实现也可直接调用其自己的 CellUpdatePortV1。旧编辑器、其他进程或者绕开本库的文件操作不受新入口约束。新入口保护本模块的 worker。Python 文件本身不是访问控制系统。
- HostPolicy 代表宿主已核验的角色配置。真实身份认证、最新授权撤销、持久化防重放和独立采纳由宿主负责。票据消费不阻止宿主为同一提案 ID 重新签发。完全相同的封印与快照可跨文件重开，入口不识别两个位级等价副本的物理归属。
- 对 [默认分支检索和差异](MAIN.json)，从 5f46a2a2 经 ececf3c5 到 f778b75a 共 40 个提交，两个比较窗口未发现 hepta-neuron 或 hepta-types 路径变化。GitHub 代码索引中 propose_cell_update 和 CellUpdatePortV1 的 Rust 命中均只包括 cell_update.rs、lib.rs 和两个测试文件。没有发现主线 Agentd 的直接调用点。索引可能滞后，不能视为完整工作区的静态调用图。这里没有更改主线或接入真实生产身份。
- 参数仍是前序 514×5 的双时钟小表，在固定网格点上修改第一时钟第 240 行的截距。合成校准检查投影从 3,195,232 变为 3,198,304。测试沿用 RecordedModel，不包含三档语音权重或跨任务收益验证。

## 复现

[RUN.json](RUN.json) 记录 Rust 1.96.0 单任务、单测试线程的离线构建与测试用时约 28.878 秒。临时目标目录为 130,806,207 字节，子进程最大高水位 RSS 为 619,960 KiB。这些指标来自整个构建和测试工程。旧 244 份和新 247 份输入在执行前后分别一致。[BUILD.log](BUILD.log) 已分离调用记录并替换私有目录。完整测试标准输出见 [TEST.log](TEST.log)。[CHECK.json](CHECK.json) 核对旧用例、新用例和全部调用行，逐项拒绝 14 种损坏输入。

使用前序生成的 U31B 三包副本、独立新目录、Rust 1.96.0、已缓存的离线依赖、系统 Python 3 和 Linux 进程高水位 RSS。从仓库根运行，目录变量使用绝对路径。编译反例要使用新建且只有一份已编译依赖的目标目录。

```sh
set -eu
T="$PWD/tools/hcsn/accept31c_20261229"
D="$PWD/research/hcsn_accept31c_20261229"
B="$PWD/research/hcsn_accept31b_20261229/MATRIX.log"
sha256sum -c "$D/SHA256SUMS"
python3 -IBS "$T/verify.py" "$B" "$D/TEST.log" "$D/CALLS.csv" | cmp - "$D/CHECK.json"
python3 -IBS "$T/stage_guard.py" "$U31B" "$U31C" "$D/SOURCE.json"
export RUSTUP_TOOLCHAIN=1.96.0 CARGO_BUILD_JOBS=1 CARGO_INCREMENTAL=0
export CARGO_PROFILE_TEST_DEBUG=0 CARGO_TERM_COLOR=never CARGO_NET_OFFLINE=true
export CARGO_TARGET_DIR="$U31C/target"
(
  cd "$U31C"
  cargo test --locked --offline -p codex-hepta-neuron -- --test-threads=1 >TEST.log 2>BUILD.raw
  grep '^HCSN31C,' BUILD.raw >CALLS.csv
)
python3 -IBS "$T/verify.py" "$B" "$U31C/TEST.log" "$U31C/CALLS.csv"
python3 -IBS "$T/probe.py" "$CARGO_TARGET_DIR/debug/deps" "$U31C/type-probe"
```

重放时应用例身份及逐条计数核验。测试时长和 stdout 哈希可能变化。
