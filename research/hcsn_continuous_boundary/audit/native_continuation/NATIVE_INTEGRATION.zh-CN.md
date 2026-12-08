# HCSN 原生接线：实际完成与剩余 gate

main 审查基线：`494689d10dde0883f9140b9ed6c42f1c97833fac`，tree `33e293f02f9cceb339ffeb8aea77832d1cd924f5`。本轮已经完成实际 adapter、Rust 内容核验、新模型 decoder 和 CPU 完整概率律推理，并写出 additive 源补丁。下面明确区分 main 中已有功能、本轮研究运行和仍未执行的生产 gate。

## 1. 已有非 BP PFT 合同与本轮实接

`hcsn_candidate.rs` 的 BP-only 合同不能接收伪造的 task-loss gradient。主线同时存在 `pft_boundary_candidate.rs`，其 `prepare_pft_boundary_publication_v1` 接收局部约束求解，不要求 BP。

本轮 `pft_adapter/` 实际执行已有 166 参数 temporal compiler，重建目标 law；构造 9 个真实数值分区（8 个 controller+initial boundary、1 个 90参数 readout），完整覆盖 166 个参数。logical owners 在这里是数学求解分区，不能称作 9 台分布式 worker。全部 raw gains 经 softplus 后严格正，最小有效 gain 约 0.390852。

Binding 明确固定 request、代码、runtime、graph、fit coordinates、SPD metric、残差权重、batch measure、base checkpoint、数据、边界目标、generation 和预算。 Python参数编译与独立资格阶段为1.80596秒，历史目标获取0.120825秒另计；Rust编译/原生owner测试与工程gate另有独立计时，不能把1.80596秒说成整条开发和部署链总耗时。worker evidence 保存实际 solver、linear、forward、receipt 四类字节，不填假 gradient。正例之后还通过了21项拒绝控制，包含一致重哈希后仍不匹配的新 family runtime 拒绝。

### 数学证书确实验算了什么

fit coordinates 使用有效正 gain 和 physical initial boundary。每个 block 显式构造 SPD 单位对角矩阵，并检查 Cholesky 重构。对于目标等式 `A theta=y`，实际构造完整 lambda，核验 `M theta=A^T W lambda`，不只写一个 metric 名字或自报 success。最大 stationarity 误差约 `5.03e-13`，完整 lambda 保留在 `linear_check.json`。

这是零参考点下的等式约束最小范数证书；完整列秩且精确可实现时解唯一。它不是任务 loss 梯度，也不是容差管中的最小参数改动。训练轨迹和两类保留轨迹均以独立 autonomous forward 实算。当前编译输入来自合成 teacher，最终参数与 base 最大差仅 `3.95e-11`，没有把条件重构写成新任务质量提升。

### 真正 Rust 接口核验

原 `Digest32::of_bytes` 使用 SHA256；StableId 为1–128字节有限ASCII语法；operation digest 是原字符串字节的hash；Generation 是非零u64；8个wire count为big endian，owner计数须可转u32。这些均由实际原 Rust 类型和 decoder 运行核实。

`pft_adapter/NATIVE_TEST_RESULT.json` 保留：原 main 两 crate 的原生产源码，PFT相关17通过、0失败、1个原有子进程入口ignored；hepta-types全部53通过。Python生成的639字节handoff、candidate和四份evidence由原Rust解码及hash复核，原prepare内容gate接受；payload/evidence/lineage变化被拒绝。

这里使用原测试fixture admission；没有为研究模型签发真实生产凭证，也没有生产发布或激活。内容gate明确不能替代科学证书或生产授权。最新 `qualification_v6` 已将实际compiler candidate升级为下面的HCSNQ001 typed envelope，并统一六项 family/profile digest。`NATIVE_V6_RESULT.json` 又实际编译真实 hepta-neuron crate 并新增原 owner 整链：原 PFT prepare→测试 key 重签对应请求→原 OwnerService publish→独立 snapshot/payload 文件→drop owner→required signed CURRENT 冷重开→load_pinned_candidate→typed decode→native predict。误差 `3.0531e-16`；payload 篡改、CURRENT 过期和 dataset withdrawal 均拒绝。PFT tests 为18通过、0失败、1个原有子进程入口ignored。真实生产 admission/publication/activation 仍未执行。

## 2. HCSNQ001 新 family 已实现

`hcsn_qvi_native/` 是独立、只依赖Rust标准库的CPU参考实现。新格式固定1,526字节：8字节magic、显式版本/dtype/拓扑、尺寸、11个固定物理常数、7个数组的rank/shape/count，以及166个little-endian f64参数。整数header使用big endian。严格拒绝错误长度、版本、dtype、形状、固定常数、非有限参数及在数值表示上变成0的gain。序列长度限制为1..16,384步，防止无界执行与trace分配；可选trace使用显式 `TraceMode` 枚举。

| 参数组 | 形状 | 个数 |
|---|---|---:|
| input | 4×5 | 20 |
| bias | 8 | 8 |
| raw_gains | 8×2 | 16 |
| links | 24 | 24 |
| initial_boundary | 8 | 8 |
| readout | 8×10 | 80 |
| offset | 10 | 10 |
| 合计 | 7组 | 166 |

kernel包括8cells、40active bins、8个真实remaining-age FIFO bins、escape ledger、移动边界、QVI C/R两通道、B3重置，并把release沉积在**新**边界frame。没有把FIFO降成一个hazard标量，没有用`exp(dt Q)`代替明确的Euler/shift合同；只有归一化边界跨层传递，C/R law observations始终在本cell内。

HCSNPD01的24cells/10,664bytes/scalar-f32/dt=.2/threshold=.5保持独立。新family不能被旧decoder静默接受。

## 3. 已实际完成的 native 数值资格

`hcsn_qvi_native/results/NATIVE_QVI_RESULT.json` 是早期 mini crate 科学运行；`pft_adapter/NATIVE_V6_RESULT.json` 又在真实 main hepta-neuron crate 上运行同一新core。两次均5个测试通过；7cases共704个sample-steps，包括合法teacher、16/64/128/192步、两侧接近边界、以及真实训练checkpoint。

| 每步与独立NumPy oracle对照 | 最大绝对误差 |
|---|---:|
| boundary | 5.55e-17 |
| C/R observations | 1.17e-15 |
| drive | 7.11e-15 |
| active law | 1.67e-16 |
| age law | 1.39e-17 |
| escape ledger | 1.29e-26 |
| logits | 8.88e-15 |

测试另外独立验证新frame物理reset一阶矩、8age完整延迟、非有限/错误shape拒绝、非法状态/速度拒绝，以及改下层law而保持边界时上层drive不变。

### 真实权重与anchor折叠

raw QVI checkpoint导出后，对已收集1,495开发样本的原Torch FP32 logits：native f64最大差2.08e-5，argmax变化0，1135/1495正确（75.9197%）。

anchored checkpoint按 `W_eff=W_prime/scale`、`offset_eff=offset_prime-phi_theta(anchor)@W_eff`折叠，仍只有166参数。phi由固定checkpoint的独立f64 oracle计算，同f64表达式代数误差7.11e-15。部署时没有额外anchor前向。对原Torch FP32 logits最大差1.2104e-4，argmax变化0，1357/1495正确（90.7692%）。

这不是逐bit浮点一致；FP32派生buffers与f64数学常数的区别明确保留。两个native输出binary、所有输入/原prediction hash与折叠记录已保存。真实hepta-neuron crate 的 CPU 各约0.31秒处理1,495×80steps（此前mini crate约0.34秒）只是本机观测，未当成训练加速或跨设备公平对比。

## 4. 实际 additive 源补丁

生产接口的核心为4个增量文件；最终 `native_integration_patch/` 还包含永久crate回归测试、冻结fixture以及Bazel数据声明：

- `hepta-neuron/src/hcsn_qvi.rs`：完整新core；`lib.rs`新增独立public模块。
- `hepta-agentd/src/hcsn_qvi_model.rs`：新profile及`load_qvi`/`predict_qvi`只读消费者；`lib.rs`导出新类型。

消费者逐条保留旧消费者的所有权边界：真实`read_source`，Replay purpose及source lineage，dataset withdrawal、owner ready/current registry/trust，独立File冷加载、注册V2manifest、RevalidatingCandidate，并在load后再次读取source。在每次预测前复核；任一步失败丢掉cached state。输出`AuthorityPosture::DENY_ALL`，没有raw-model activation旁路。

新family 六项 pin（schema/runtime/device/objective/compatibility/normalization）在 producer、Rust core 和 consumer 中一致，并经过实际拒绝控制。输入是已归一化的5-feature序列，model内部不秘密复制旧PD01输入统计。后续producer必须继续绑定相同profile；不能仅因两个模型都输出10个logit就宣称兼容。

完整Agentd crate已经在真实完整主仓workspace中实际编译、链接并跑过原just/nextest：第一轮完整依赖编译及旧PEN撤回回归通过，合计739.63秒。随后3个新QVI consumer测试全部通过，实际创建Memory Replay grant、test-signed owner publication，并经过新`load_qvi`/`predict_qvi`。原raw模型对独立NumPy logits误差为`2.6645352591003757e-15`；非有限输入、真实Memory撤回、dataset withdrawal均销毁handle，后续预测或reload拒绝；5类已签名但不兼容的schema/source/normalization/predecessor/payload候选被拒绝。这里的Memory/owner代码真实运行，但使用临时测试数据和测试key，不能称为已获生产授权或已上线。

永久consumer tests作为`shared_terminal_runtime`内的`#[cfg(test)]`子模块，与原PEN tests使用相同私有字段访问范围。第一次放在兄弟module的harness编译因29个私有字段访问错误失败，已保留原回执；随后通过正确的模块归属修复，没有扩大owner字段可见性。原PEN runtime行为不变。

数值fixture通过`include_bytes!`固定，neuron和agentd的BUILD.bazel显式声明对应compile_data。完整1,495样本回归还固定0个argmax差异、1135/1357正确数，以及两个checkpoint各自的FP32→f64容差；这些是已冻结模型的回归限制，不能挪作模型选择或新科学优势证据。

## 5. 仓库规则与验证层级

固定 main 的 AGENTS.md 要求 Rust 改动后 `just fmt`，项目测试通过 `just test`，大改动用 `just fix -p`；root justfile 的 test 实际走 `scripts/run-nextest.py` 与 nextest local profile。已完成的原 Cargo tests 明确仅作为科学互操作证据。进一步原 recipe 的运行记录独立保留：四 crate 隔离工程 `just fmt` 与 `just fix -p codex-hepta-neuron` 成功，初次 test 缺 nextest（101），安装后原 nextest config 因缺少完整 workspace package overrides 拒绝（96），都发生在科学测试前。随后直接 Git fetch 固定 main 到完整新 checkout，保持原 Rust1.96/justfile/nextest config，在完整 workspace 的 `just test --offline --release -p codex-hepta-neuron` 中新增两个 integration binaries 的 **5/5 tests 实际通过**（15.50s含编译）。结果在 `pft_adapter/FULL_MAIN_NEURON_JUST_RESULT.json`。随后完整Agentd依赖编译、1个原PEN测试以及3个新QVI consumer测试均实际通过；原始回执保存在 `pft_adapter/main_gates/`。这些是明确scoped的原仓库recipe结果，不是全仓CI、全Agentd测试套件或Bazel测试已通过。永久测试接线后的最终原recipe全部通过：neuron `just fix` 11.0218秒；Agentd `just fix` 33.3115秒；`just fmt` 0.25034秒；永久neuron 5/5 tests（10.7957秒含编译）；永久consumer 3项加旧PEN撤回1项共4/4（425.1823秒含依赖编译，259项无关测试按明确filter跳过）。精确汇总为 `pft_adapter/FINAL_NATIVE_GATE_SUMMARY.json`，原始V3/V4/V5回执与最终28文件SHA在 `pft_adapter/main_gates/`。

最终还保留了两次永久接线的工具/测试失败：测试导入未声明的pretty_assertions导致101，修复为crate既有标准断言；原Bazel formatter缺dotslash导致fmt1，依固定main的docs/install.md安装官方locked DotSlash0.5.7后通过。未加Cargo依赖，也未改formatter/nextest规则。Clippy对两处无关旧代码的自动建议已记录diff并恢复为固定main，不混入本补丁。实际codex-rs Rust override及target编译元数据均为1.96.0；包装脚本在仓库根目录额外查询的全局rustc1.100.0被单独解释，没有把它当本次编译器。

补丁按核心实现与永久回归分阶段审查：新neuron family/decoder/full-law core、Agentd只读消费接口、neuron数值fixture与测试、consumer来源/撤回回归。没有修改Cargo.toml、Cargo.lock、原nextest过滤规则或旧PD01实现；PFT测试的neuron dev-dependency只存在于独立研究workspace。

## 6. 仍需闭合的生产与算法部分

生产端还需要实际worker dispatch、由真实任务来源授权的producer admission与signed owner publication，以及独立选择/激活流程；当前runtime协议/resident enum没有新增QVI请求分支。精确边界另见 `NATIVE_CLOSURE_BOUNDARIES.zh-CN.md`。匹配profile的冷加载与撤回/失效行为已由原生真实代码在测试权限下验证；仍不能用这份测试权限替代部署权限。测试fixture的私有test key不具备生产权限，绝不替代上述链路。

算法端的多seed进展应与原合成teacher编译分开：独立label-only variable projection已实际跑3个seed，让全部76个hidden参数变化，使用训练集内固定5999/1495开发划分与inner512/256。相同每seed 60 CPU秒预算下，forward-only direct VP均值78.8629%，fixed representation+ridge为74.0022%，BP VP-Adam为79.6433%；direct相对BP一胜一平一负，没有全面训练优势。原科学wall合计543.9668秒，另一个原artifact恢复重建179.6292秒；含恢复的完整launcher合计740.1562秒，不含排队/I/O。数据及边界见相邻weight研究的`variable_projection_analysis/RESULTS.zh-CN.md`和`WEIGHT_RESEARCH_REPORT.zh-CN.md`。

这些结果支持继续研究标签驱动隐藏边界，但不能消除全模态、模型规模、同质量成本曲线和编辑泛化限制。已有NDU/WSP比较器可复用质量/保留/成本数据，目前没有证据证明新网络普遍优于Transformer或可取代所有BP。

原接口：[PFT contract](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/494689d10dde0883f9140b9ed6c42f1c97833fac/codex-rs/hepta-learning-artifacts/src/pft_boundary_candidate.rs)、[原PD01 consumer](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/494689d10dde0883f9140b9ed6c42f1c97833fac/codex-rs/hepta-agentd/src/hcsn_pen_model.rs)。

### 完整受影响crate回归（后续实际运行）

固定main的AGENTS要求测试被修改的完整项目；因此在最终源码冻结后，用同一完整workspace、Rust1.96、原justfile和nextest local配置继续运行两个完整crate。`just test --offline --release -p codex-hepta-neuron`运行199项，199通过、0跳过，28.4322秒含编译（测试2.001秒）。`just test --offline -p codex-hepta-agentd`运行318项，315通过、3失败，另有6项原本ignored，756.8150秒含编译（测试96.103秒）。新增QVI三项和原PEN回归在此完整运行中仍通过。

三个失败均为原有native terminal capture集成测试，原nextest每项自动尝试两次均报`Errno122 / QuotaExceeded / Disk quota exceeded`。固定main的`hepta-agentd/tests/support/native_capture_driver_host.rs`第53行，为保证Unix socket路径长度而硬编码`tempdir_in("/tmp")`，不采用已配置的任务专属home TMPDIR；本次执行环境的/tmp用户配额阻止测试fixture创建。没有改测试、nextest重试/过滤、挂载或配额，也没有清理他人目录。因此完整Agentd套件未通过，不能把315通过或此前相关9项通过写成全绿。完整原回执为`pft_adapter/main_gates/FULL_AFFECTED_CRATES_V1_RESULT.json`，SHA `dd3448aa36153de676941aff02f90a76a64e9aa41e45003cb7bd67f075fce84c`；公开版另保留对应公开副本SHA。

## 公开证据说明

本文引用的运行回执为公开副本：仅移除运行者目录前缀；命令参数、时间、退出码、测试结果及数值保持原义。原始文件SHA、公开副本SHA和每一处字节偏移替换记录见`PUBLIC_REDACTION_MAP.json`（在本证据目录根部）。所有生产/科学源码、权重、数值fixture及Git补丁保持原字节。历史V6档案中的源码与lock成员也保持原字节；档案内日志的目录前缀和归档owner/time元数据已规范化，因此公开档案SHA与原始档案SHA不同，二者均明确保留。`pft_adapter/FINAL_NATIVE_GATE_SUMMARY.json`中的evidence_sha256对应公开副本，original_evidence_sha256对应原回执。
