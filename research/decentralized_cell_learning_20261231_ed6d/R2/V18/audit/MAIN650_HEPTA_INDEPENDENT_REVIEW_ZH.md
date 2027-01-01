# Main650：Cell / Gamma / HIA / Phase 增量审阅

固定截点为 `65034801a8272cc693b9fe8046a85ed397252dda`，根树 `305b998f25d440f7bbb19eb474f4135a06319e31`。本审阅未编译、运行模型、调用科学候选或重新执行测试；只读源码、现存结果、完整 CI 原件及对象身份。目录覆盖使用根代理已完成的非截断盘点，语义阅读范围另列。

## 可直接用于总报告的结论

| 工作 | 可确认进度 | 仍不能主张 |
| --- | --- | --- |
| Gamma CLI v2 | 13 个实际子进程的保存报告/拒绝合同全部符合预期；严格校验九项 bool 门、aggregate、重复键、NaN、隔离模式及源字节 | 这 13 项没有执行原科学 driver，不能加到原 6708 系数检查；新版默认正向科学加载路径仍无本轮执行资格 |
| Gaussian HIA pairwise R1 | 已形成 16 函数、147 块、1159 操作及受限除法的源码候选；修正最小正规数舍入边界；完成机械生成/静态计数 | parser、ownership checker、compiler、VM、native、service、owner/adoption 均为 0；静态 tick 上界不是速度实测 |
| Phase 跨进程恢复 CI | 运行 53121079421 / job 164496271149 已实际成功；定向 1 pass、507 skipped；完整 neuron crate 507 pass、1 skipped；随后 fix/fmt 均 exit 0 | 同一合成 case 执行两次，不是两个独立场景；没有 crash、跨平台、跨权重迁移或 Agentd 生产采用资格；格式化后字节未重测 |
| HCSN / NDU 导航更新 | 按固定源区分时钟、控制量、受限解析控制及历史发布；新增数学和资格导航可用 | 提交数、目录数、历史原件整合不等于新实验或全部 blocker 闭合 |

主干 `7026→650` 的 186 blob 增量包含 169 新增、17 修改、0 删除，**没有 codex-rs 修改**。原 7026 生产 Rust 审阅仍对应同一字节；新 Phase CI 为固定基座加两份测试 overlay，不是此段主干新增生产逻辑。完整 53,707 blob 清点和 186 后像身份由根代理取得，本审阅不把它称为全仓逐行审计。

## 1. Gamma：报告门与科学门分开

完整读了 `check_cli_contract.py`、`qualify_cli_v2.py`、README、协议、结果与执行回执。检查器固定原 manifest `d14f01b44c3638e0d2a79345469ee07b298d46a409d3c9c776733f438e63f4ee`，验证六份科学输入；科学加载要求 `-I`，按已验字节创建模块。保存报告入口不会因 all_passed=true 自动认证报告来源。

13 个子进程中，合法保存报告 exit 0，存在 false 的合法报告 exit 1；其余 11 个畸形/隔离/来源/已有输出负控 exit 2。各子进程均记录 candidate_namespace_loaded=false、original_driver_executed=false。敌对 cwd/PYTHONPATH 的模块未被使用。外层从派发到 stdout/stderr fsync 为 4.483281052 秒，不包括后继原件保全成本。

完整读取了 22,089 B 的 `PUBLIC_RECORDS_R0.zip`，54 成员；它是公开子集，部分 argv 路径被脱敏，不能称全部私有原 envelope。公开保存复核的 161 项和原 6708 科学检查分别保留；原 M=256 的截断预算约 2.5e-39 不是预测 F64 误差，原预测区间最大宽约 8.33e-14。这里没有重新求值这些科学结果。

固定入口：[Gamma CLI](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/65034801a8272cc693b9fe8046a85ed397252dda/research/cell_system_review_20261231/gamma_phase_cli_v2)。

## 2. Gaussian R1：有具体修复，仍属源码候选

完整读了作者源码、profile dispatch、model packer、静态计数器及六份合同/结果说明；生成汇编按身份读取和关键边界对照，没有把全部 62 KB 生成程序或整个编译器重新证明。

R1 在既有正正规数输入域中处理 E=0、q=2^53−1 的下溢边缘：最大次正规数与最小正规数的精确中点应按 ties-to-even 返回最小正规数。旧 R0 拒绝该合法舍入结果；新分支先处理这一区域，再保留原正常指数 RNE 路径。它不是通用 IEEE division 实现，其他次正规/非法域仍拒绝。原 R0 远端尝试 UNKNOWN 保留，R1 没有派发。

冻结 HIA compiler 为另一个仓库 `TrillionniumFoundation/Hepta` 的 `4959d90065628ef211531e7272e74d4f980d11b3`；固定 AgentService 不转发 `binary64_sse2`，直接 compiler-library 候选不等于已接正式服务。不能把本轮另有整数 HIA 核通过移借至此。

`gp_seed/gp_step` 使用 1712 B 模型、17584 B 状态、128 B control；2178 个质量坐标对应 2×33×33。条件静态界 seed 2,606,801 ticks / step 7,328,998 ticks，43,560 B scratch；这些不是实测 wall、RSS 或网络效益。普通拒绝不写输出的合同与 allocation/budget trap 分开；marker=1 不单独授权成功。state 内摘要/版本仍须真实 host 核验，不能自授 owner 权限。`gp_step` 的 forecast 是本次观察前预测，不能说成 T=64 消费后的新预测。

固定入口：[HIA pairwise R1](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/65034801a8272cc693b9fe8046a85ed397252dda/research/cell_system_review_20261231/pred_continuous_prior/hia_pairwise_r1)。

## 3. Phase：新 CI 已回收完整原件

不能继续沿用冻结 README 的“待执行”描述。固定 main650 的 [真实运行](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/53121079421) 已于 2027-01-01 09:53:17 UTC 完成成功。其冻结 baseline 为 `d10cb2a86fcf6ee10514ae9a62abb18f582a4bf9`；直接读取两份 Git tree 后确认 d10 与 650 的 **codex-rs 树均为 `c3a598f7b0b10a6e64ee03b4def32a1d52c5541c`**，scripts/hia 树也相同。因此不能把它误称为测试另一套过时的生产 Rust，但 overlay 的新测试仍未作为 main 生产源码注册。

本次已下载 artifact 18394701141，ZIP 110927 B，SHA256 `f2f68d5758824fcabed63826d832850f81eea29ef806d82277d6676d091e1c6c`。42 个普通文件、634115 B 内容已全部读满并经 ZIP CRC；源 manifest、原日志、过程证据和最终状态均保留。

| 原步骤 | 实际结果 | 命令 wall |
| --- | --- | ---: |
| 定向 just test | 1 pass / 507 skipped / 8 binaries | 30.419415 s |
| 完整 neuron crate | 507 pass / 1 skipped / 8 binaries | 11.443975 s |
| scoped just fix | exit 0 | 14.413104 s |
| just fmt | exit 0 | 0.407420 s |

nextest 自身测试 summary 分别为 0.040 s 与 10.238 s，与整条命令成本不同。两次记录相同 ELF：17816752 B、SHA256 `f3d5013f76a7676a015dbee0caddf2d91da1b9cd4edbb7d33261bb69bd64aef1`。归档保存该身份，没有保存 ELF 本体。

两组真实 producer/consumer PID 分别为 10797/10799 和 11013/11021。只读原 JSON 比较确认：consumer.before 与 producer.after 完全相等，binding 相同，四个 replay receipt 与原 receipt 相同，consumer 后继三条序列均到 4。producer 5 次 encoder/model、consumer 3 次；重放四项未重新消费模型。新进程先按原 journal/witness 恢复，再读取 producer 的期望摘要；固定的错 genesis 与旧 prepared capability 被拒绝，后者为 CommitConflict。

这覆盖同二进制、同平台、正常退出、可信 fixture namespace 下的父/两个 shadow child 恢复；不是 kill/restart/crash-safe 全域证明，也未验证模型权重编辑、父 fence、routing cutover 或真实 Agentd 调用。生产模型仍是固定 17 个 F32 参数、两传感器、单 rate 合同，未新增自然任务样本。原物理 journal/witness 在 fixture 清理时删除；artifact 保存快照、摘要、回执和完整进程 IO，不能称完整磁盘 journal 已交付。

实际 `COMPLETE.json` 明确 final_bytes_tested=false、tested_equals_final=false。clone 测试源保持 15081 B；process fixture 由 15447 B 格式化为 17748 B，已分别保存 before/after。没有格式后重测；不把 507 pass 说成最终格式化字节又跑一遍。此 artifact 没有 JUnit 文件，不以协议预期替代实际文件集合。

## 4. 架构、控制和历史资格的准确使用

最新神经生物学提案保留七族和原 owner/single-writer，明确是提案，尚无自然模态 encoder、共同效用与多代 RSI 的已实现结论。外部论文链接在本轮没有另作文献事实核验，不把仓内综述当独立文献审计。

NDU 增量审阅对 770c 固定截点只读 13 份重点材料，六个子树清点 1024 文件路径；它明确不是完整 portfolio 内容审计。Bank6 的六项普通合成测试不能写为真实 bank/model 调用；finite12 renderer 窗口实际仅到 prepare/oracle/Core，emit/evaluate/VM/native/postcheck/adopt 均为 0，窗口超时及原 context 过期保留。

计算服务份额、环境物理率、终端输出权重需分别建模。暂停模态不会暂停外部环境；给同父 posterior 换 rate/emission 也不会自动得到新模型下的旧历史后验。旧表示是否充分、重放、参数生效时刻和新 owner 约束仍独立。

HCSN 台账新增费用区域、预定时钟、单细胞控制、发放率编辑和历史事件整合。本轮读取这些新增台账字段与固定审阅文件，没有独立重跑其中 127/3300/3265/753 或旧 174 项。7026 熵控制审阅指出的旧 `h−age` 误判不能直接继续写为 650 尚未修复：650 已有共享核心和 ScheduledLaw 的精确边界修订，其 299/341 有限检查及 resolved-tiny 的 20% 时间误差边界由根代理另审；旧完整科学面板并未自动转移。

## 阅读范围与保存方式

本报告的全文语义阅读集中在 Gamma 两个入口源码及原协议/结果、Gaussian 作者/dispatch/packer/计数器及合同、Phase workflow/driver/两 fixture 和新 CI 原日志/过程回执、NDU/R19 增量审阅、神经生物提案；对大型总 README/VALIDATION/registry 使用 7026→650 的完整修改 hunks，对部分来源清单仅做结构/身份读取。完整源清单随包记录；没有声称对全 1.29 GB 仓库逐行证明。

本审阅新增科学执行 0、编译 0、模型调用 0、测试执行 0、远端 ref 修改 0。新的 Phase 成功是上游真实 CI 的只读回收，Gamma/其他历史资格仍属于各自原执行。
