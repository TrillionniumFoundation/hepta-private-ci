# 共享编码器投影：HIA 原生执行、扰动界与云端复核

审计基线为 `079a89e8b0dc18b7b3ac67614453c6badc859322`，记录日期为 2027-01-01。本目录新增独立验证和保持条件推导，没有改变现有 HIA 数值源、Cargo feature、运行时授权、晋升状态或原产品合同。

## 已完成的工作及边界

原有 `hia/neuron_multimodal_affine.hepta` 已通过安装中的正式 HIA 工具链导入、Core 接纳、直接机器码生成、实际产物编码复核，再由独立子进程执行完整 136 例。另有正式 `hia_evaluate` 的 32 例小面板。Colab 实际执行了投影扰动界的确定性数学检查，并取回与本地逐字节相同的结果；本任务的云端运行时已经释放。

以下四层不能相互替代：

| 层次 | 本次实际状态 | 可支持的结论 |
|---|---|---|
| 仓库产品合同 | 仍为 `SOURCE_ONLY`；`whole_owner_migrated=false`；`default_product_dispatch_qualified=false` | 源与 adapter 已存在，产品默认/native 全面资格尚未闭合 |
| 独立原生实验 | 同一实际 `.so` 的 `f0` 完成 136/136 例，完整 source/output/workspace 及前后哨兵一致 | 该固定产物、平台、ABI 调用面板的有限正确性证据 |
| 正式 HIA evaluate | 固定的 32 例子集；报告与工作负载完整；终止确认；`outcome=unchanged` | 此子集的 VM/native 与快照核对；基线和候选实际是同一原生产物 |
| 完整 owner 产品资格 | 本目录未执行锁定 B1/B2/B3、原版 Rust 数值参照、六组 default/native owner profiles 及原 f32/f32le gates | 不能据此宣称整个 `hepta-neuron`、CellHead 或产品已迁移/已合格 |

现有合同和调用链见 [`neuron_multimodal_affine.buffer_contract.json`](../../../../hia/neuron_multimodal_affine.buffer_contract.json)、[`multimodal_stem.rs`](../../../../codex-rs/hepta-neuron/src/multimodal_stem.rs)、[`multimodal_stem_native.rs`](../../../../codex-rs/hepta-neuron/src/multimodal_stem_native.rs)。实际 HIA consumer 是 `MultimodalStemProjectionV1::project -> ModalityProjectorV1::project`。每个到达的输出行调用一次 native 数值核；这不是 CellHead 已使用该数值核的证据。

[`CellHeadV1::evaluate`](../../../../codex-rs/hepta-neuron/src/cell_head.rs) 当前仍使用 Rust `i128` 累加与除法。其 action/value/uncertainty 三类行具有相同的 Q24 affine 数学形式，因此可以复用下面的数学保持条件；语言迁移和 owner 资格仍需独立完成。

## 固定输入与原生产物身份

| 对象 | SHA-256 |
|---|---|
| 原 HIA 源，8210 B | `dd5ea84872edd38ec646112694f108b8de7dc36a71163e46edf69d1c2fcce148` |
| 规范 Core | `db6088aa05e8b53ccad7b275fc753cddb7447b032da56ab45cb2ed53b15ce329` |
| 实际 ELF shared，17920 B | `11f6ebf4f8d7feca737e7e01cf07d0c81afff3a642cf900f5e102de4a95c9cba` |
| 完整 136 例 workload，773026 B | `de96fca7c219d1dea88d3d683644ad3ffcfba9cf727a16e46af54e339ad3a0fd` |
| 正式 32 例 workload，32172 B | `bbc1090fbd93ad6d97f3a82870fcb51fb29e74fbe19edc872b9ac57b79fe469c` |
| 独立原生完整 transcript，2385100 B | `3f1caed12310acd67e10f14cee47879a184908454dbc7e72597e0d681989f6a5` |

原生代码由安装中的 `hia-direct` backend 生成；没有 LLVM codegen、外部 assembler、C/Rust 数值重写或隐式优化器回退。shared 产物使用单独记录的 GNU linker。该安装的 manifest 同时明确 `self_hosted=false`，不能把本次工具路径称为产品锁定 B3 自举流程。

`core_admission=proved` 仅表示确切 Core 被安装中的全程序 checker 接纳。`encoding_check=proved` 表示实际产物与同一实现从确切 Core 重新发射、链接的完整字节相等，并检查封闭符号/ABI inventory。它不是独立的 Core-to-machine 语义精化证明；当前独立 native refinement profile 不覆盖这里的 borrowed-buffer 程序。正式回执保存了这些未证明义务，没有把有限样本通过写成全输入证明。

### 136 例实际返回

| 实际结果 | 数量 | 含义 |
|---|---:|---|
| 返回 `32`，reply status `0` | 63 | 合法数值结果 |
| 返回 `32`，reply status `1` | 6 | 正确返回 `OutputRangeViolation`，结果字为零 |
| 返回 `4294967294` | 16 | 有效 framing、输出不足 32 B，输出保持原状 |
| 返回 `4294967295` | 51 | schema/count/exact-length/workspace/数值域拒绝，缓冲区保持原状 |
| 合计 | 136 | 全部满足各自预期；拒绝不计为数值成功 |

面板包括 4096 维正负越界、最大幅值的高 limb 抵消、零权重、只做一次最终截断、接近输出闭区间的分数边界、固定种子样本、畸形帧和检查优先级。独立 oracle 只解码公开合同并用任意精度整数运算，不调用 HIA 实现，也没有复制 Rust 原函数作为参照；因此它不能代替合同要求的原版 Rust qualification。

每个调用使用新建、互不别名、故意不对齐的 live buffer；前缀 33 B、后缀 49 B。transcript 保留调用前、调用后和预期的完整三个 buffer，而不是仅保存预期 hash。输入 source、workspace、output suffix 与哨兵都逐字节核对。源、oracle、workload、native 和 harness 的文件 hash 在执行前后再次核对。

返回类型正式为 `u32`；harness 额外读取原始 `u64` 返回寄存器。136 次均观察到高 32 位为零，但高位零扩展仅是实现观察，不是额外添加的 C ABI 义务。合同判定使用低 32 位。子进程设置 30 s CPU、512 MiB 地址空间、45 s 父进程墙钟超时；这些是实验监督限制，不是程序资源上界证明。

正式 32 例面板的选择规则是：从同一完整 workload 顺序筛出 source 十六进制文本长度小于 2500 的条目，再取前 32 例。它没有覆盖完整 4096 维边界及全部拒绝输入。全量 workload 超过 inline 64 KiB 接口；远程 path capture 被固定 intake policy 拒绝后，保留拒绝、使用该小面板生成和正式执行，再通过 `hia_read` 取得同源实际 native 产物做独立全量 ABI 检查。没有放宽 intake policy 或把拒绝算作通过。

## 一般扰动界及其证明

令 `Q=2^24`、`M=8Q`。单行旧参数为 `(b,w,x)`，候选为 `(b',w',x')`。所有量都指编码后的整数，不是实数浮点近似。定义

\[
 S=Qb+\sum_jw_jx_j,\qquad S'=Qb'+\sum_jw'_jx'_j,
 \qquad q(S)=\operatorname{trunc}_0(S/Q).
\]

在源合同规定的全部输入域内，累加器的任意部分和绝对值至多 `2^66+2^51`。这个界与双 limb 实现已经写在原合同中，本目录没有把它重复计为新发现。

本次新增的候选变化界为

\[
 D=Q|b'-b|+\sum_j|w_j|\,|x'_j-x_j|
                +\sum_j|w'_j-w_j|\,|x'_j|.
\]

由恒等式 `w'x'-wx = w(x'-x)+(w'-w)x'` 与三角不等式，直接得到 `|S'-S| <= D`。它同时处理共享编码器引起的 feature 变化和该 Cell 私有权重、bias 变化，未省略交叉项。

对任意整数 `A,B`、正整数 `Q`，有

\[
 |q(A)-q(B)|\le\left\lceil |A-B|/Q\right\rceil.
\]

证明可按符号分开：同号时是 floor/ceil 的标准步长界；异号时，差的绝对值等于两个非负 floor 之和，至多等于合并绝对距离的 floor，因而也不超过上述 ceil。于是整数输出漂移满足

\[
 \varepsilon=\lceil D/Q\rceil,\qquad |q(S')-q(S)|\le\varepsilon.
\]

可用的候选范围充分条件为

\[
 |S|+D < (M+1)Q.
\]

由 `|S'| <= |S|+D` 和向零截断，候选整数输出必在 `[-M,M]`。严格小于 `(M+1)Q` 保留了原合同允许的分数边界；将它误写为 `|S|+D <= MQ` 会无故拒绝一部分合法候选。此条件只处理数值范围，输入 framing、合法数值域、所有权和 binding/generation 仍需分别成立。

若只知道保护输入邻域满足 `|x'_j-x_j| <= rho_j`，可用更保守、预先可算的

\[
 \overline D=Q|b'-b|+\sum_j|w_j|\rho_j+
                  \sum_j|w'_j-w_j|(|x_j|+\rho_j).
\]

同理，上一层投影给出的整数误差界可作为下一层固定 CellHead 的 feature 误差半径，从而分层计算 protected inputs 的输出误差。这个组合依赖正确对齐的维数、行顺序、roster 与版本绑定，不能仅凭两个 hash 字符串相同的外观推断有效。

### 与真实 Cell 路由条件衔接

[`CellCircuitRouteV1::evaluate_route`](../../../../codex-rs/hepta-intelligence/src/cell_circuit_route.rs) 选择第一个最大 score；只有 head 未 abstain，且 winner 对每个竞争行的 gap 都达到 `minimum_margin_q24`，才选择对应边。仅保持 argmax 不足以保证实际路由继续发放。

假设旧 action score 为 `s_i`，逐行整数误差界为 `epsilon_i`，旧 winner 为 `a`，margin `m`、uncertainty 阈值 `tau`、action roster 和对应边映射保持不变。以下为充分条件：

1. 对每个 `b != a`，`s_a-s_b > epsilon_a+epsilon_b`，保证候选仍有相同唯一 argmax，避免最大值平局改变 roster 位置。
2. 同时对每个 `b != a`，`s_a-s_b >= m+epsilon_a+epsilon_b`，保证候选 gap 仍满足真实 router margin。
3. 若旧 uncertainty `u <= tau`，需 `0 <= u-epsilon_u` 且 `u+epsilon_u <= tau`，保证非负且继续 nonabstain。
4. 若旧 uncertainty 导致 abstain，`u-epsilon_u > tau` 可保持该原因的 abstain。它不自动覆盖原来仅由 margin 不足产生的 abstain。
5. action、value、uncertainty 的所有行都需 `-M <= s_i-epsilon_i` 且 `s_i+epsilon_i <= M`，并满足合法 candidate 参数和 feature 域。

这些条件只保证正确绑定、合法执行前提下的数值分支保持。更新 encoder/head 之后必须建立正确的新 binding 与 generation；保持数值决策不等于允许混用旧版本，也不等于获得外部动作许可。它们没有证明 reward 增益、全域任务 retention、因果世界模型正确性或 RSI。

上述 consumer 推论是与主审计共同细化的同一个命题。`check_route_bounds.py` 只对它做有限穷举检查，不是新增的独立任务收益样本。570 组 score/error/margin 条件对应 3098 个候选 score 对，102 组 uncertainty 条件对应 268 个候选 uncertainty；三个反例检查分别说明 argmax 保持不等于 margin 保持、非严格 gap 的平局风险、阈值变更的影响。所有检查无违反。文件重命名及实际执行源码 hash 见 `filename_mapping.json`；原结果字节与历史 schema 未改，没有因为重命名重跑数值任务。

## Colab 实验与失败保留

`prepare_affine_audit.py` 的数学实验检查了 11837 个小尺度截断数对和 10000 个固定种子 Q24 perturbation 对，零违反；575 个变化界达到等号，最大实际整数漂移为 2337。10000 对都在此构造分布中通过范围条件。这些统计不能推断任意真实训练更新的接受率；一般保证来自上面的代数证明。

`projection_change_cloud.py` 通过 hepta-runtime 的现行 `hepta-compute` launcher 在 Colab CPU 实际执行。其 source SHA 为 `80e126a2b06f84d4eb252c091661fa3a6a79a08b4b86d76a9c8ede826c7d8745`。输出 568 B，SHA 为 `952da5d00bd81932dfc2561d678283fb2fd4283f6ff968321179211a0c8b4e0f`，与本地结果逐字节一致。`native_calls=0` 明确表示云端这个实验只做任意精度整数检查，不把它伪称为云端 HIA native 执行。

| 尝试 | 实际结果 | 处理 |
|---|---|---|
| Colab v1 | adapter 额外传入脚本路径，argparse 拒绝；无科学结果 | 保留完整失败与 stderr；本任务 runtime 已释放 |
| Colab v2 | `COLAB_RUNTIME_NOT_TASK_OWNED`；runtime/kernel submit 均为 0 | 未接管、未释放其他任务的运行时 |
| Colab v3 初次 execute CLI | `--json` 不适用于该子命令，CLI 拒绝 | 保留错误；同一 router request 用正确 argv 继续，未增加云端实验派发 |
| Colab v3 实际执行 | `compute_succeeded=true`，一次 submit；产物 hash 核对；`COLLECTED` | 只释放本任务拥有的 runtime/kernel，release 确认 |
| HIA context v1 | emit 成功后，encoding_check 因总墙钟 300 s 过期被拒绝 | 保留原拒绝；新 context 显式给 1800 s 总预算，native 预算仍 30 s，完整重走验证 |

Colab v2 在 plan 时观察到空闲，但执行时发现外部所有权。现有回执明确 `atomic_snapshot=false`、`allocation_guarantee=false`；当前证据支持正常的非原子观察/执行竞态与所有权保护，不能单凭此事判定 launcher 存在“计划时必定能预判”的缺陷。没有修改租约、intake policy 或服务配置。Kaggle 的已配置账号在发现阶段返回 401 需刷新登录，本次成功实验由 Colab 完成。

本目录没有运行 40 小时实验，也没有创建周期续研自动化；没有把挂时长当成研究进展。测量中的 0.041 s 原生循环墙钟包含快照写盘，且没有不同优化候选比较，不能用作 speedup 结论。正式 evaluate 的目标是产物字节数，基线/候选同为 17920 B、improvement ratio 为 0。费用账本还含服务历史未归属的 discovery/read 调用；外部模型/工具总费用不完整，不能把它们都算到本次，也不能据此宣称净优化收益。

## 下一步最小闭合路线

1. 先用当前锁定源和正式产品 build/validate 流程完成 affine 原合同的原版 Rust 对照、B1/B2/B3 与六组 owner profiles。现有独立证据可复用为补充，不能变更合同里的 qualification 位代替执行。
2. 给冻结 candidate manifest 增加受保护输入/邻域及逐行误差预算的版本绑定，记录每行 `D`、`epsilon`、范围与 margin/uncertainty 判定结果。先作为拒绝条件接入，不从它直接生成晋升许可。
3. 对完整共享 encoder + CellHead + router 链跑固定任务集，记录候选收益、回归、abstain 变化和所有评估成本，再做受控晋升。数学保持条件可拒绝明显越界候选，但不能取代 held-out task 证据。
4. 若要迁移 CellHead 数值部分至 HIA，应建立它自己的完整 ABI/错误优先级/绑定检查和 owner gates。当前已验证的是 ModalityProjector 的行，不应把相同公式当作已经完成该 consumer 集成。

## 文件与复现

`prepare_affine_audit.py` 是原始、hash 固定的 workload/oracle 与投影数学检查；`run_native_audit.py` 是一次性子进程 supervisor 和实际 ABI 记录器。`native_full136_transcript.jsonl.gz` 可解压取得逐例完整原始 buffer；`native_full136_result.json` 给出实际调用统计。`canonical32_evaluation.json`、`canonical32_measurements.json` 保存正式工具结果的公开副本。`projection_change_cloud_result.json` 是通过完整行内容重建并与 provider artifact SHA 核对的原云端结果，不是另行计算的替代结果。

原始工具回执、原 ELF 与未脱敏监督日志另行私存。安装 manifest、build/cloud 回执及含路径的报告在本目录中均为明确的脱敏副本。`publish_redacted_evidence.py` 使用列出的身份字段、其实际已知值和路径前缀做可复现替换，同时处理 JSON 内嵌文本和 UTF-8 `bytes_hex`。`redaction_manifest.json` 记录每份原始 SHA、公开副本 SHA 及规则；公开副本内部的原始 receipt/artifact hash 仍指原始字节，不应拿公开文件冒充原始回执。

可从源重新生成独立面板：

```sh
python3 prepare_affine_audit.py --generate /tmp/affine-workload
python3 prepare_affine_audit.py --audit-output /tmp/projection-change.json
python3 check_route_bounds.py
```

原生复现需要通过正式 HIA 工具取得、并核对上述 native SHA 的实际产物，再向 `run_native_audit.py` 提供 `--native`、`--native-sha256`、`--workload`、`--expected`、`--source`、`--report-dir`。不要用其他来源同名 `.so`、字符串模拟或另一个编译后端替换该实验对象。
