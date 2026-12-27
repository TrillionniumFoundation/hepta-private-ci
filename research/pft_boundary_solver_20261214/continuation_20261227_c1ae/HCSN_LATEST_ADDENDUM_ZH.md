# HCSN 最新结果追加审计：三规模实跑、基线、event stem 与 HIA

审计固定版本：TrillionniumFoundation/hepta-private-ci main 的 c0f2ddbc9fc412f910709ca9ee6585d26336e1d5（2026-12-27）。本追加核对该版本已经归档的源码、说明和执行收据，没有重跑模型、训练、资格实验或控制任务。它补充主报告；四维数值场、direct event stem、HIA moving phase 的证据分别归属各自 profile，不交叉替代。

## 1. 三档数值场确有实际构造与资格记录

已有 0.1B/0.5B/1B 是四坐标规则场的物化参数，不是通过端点识别出的 LLM 权重。构造收据的 gradient_steps、optimizer_steps 都是 0，training_gpu_used=false。实际数组数、非零数和字节如下；字节包含 NPY 头，不包含 manifest。[S1] [S2]

| 四维数值场 profile | 实际 F32 参数 | 非零参数 | 存储字节 | 块数 | 构造并完整检查秒 |
|---|---:|---:|---:|---:|---:|
| 0.1B | 99,550,567 | 97,599,838 | 398,203,548 | 10 | 5.530760 |
| 0.5B | 498,550,119 | 492,072,815 | 1,994,205,340 | 38 | 17.223752 |
| 1B | 998,191,653 | 987,235,272 | 3,992,775,060 | 66 | 42.013687 |

三档 qualification_summary 各有 7 项通过门，包含实际清单、编译来源、场、冻结输入、非法输入、真实编辑和轨迹。每档场输入 1,694 个，56 条轨迹共 2,688 步；场最大误差依次为 6.438806e-4、2.712235e-4、1.885320e-4，状态最大误差为 2.671999e-4、1.771100e-4、1.161038e-4。[S1] [S3]

**能够关闭的是“只有虚拟规模、未写实际数组”的疑问。** 本审查没有重新下载约 6.385 GB 的全部权重并复算其哈希；实际运行证据来自固定提交中的归档收据。参数数量也不是独立知识数量。轨迹参考共享原标量物理求解器，因此不是对整个物理求解器的第二份独立推导。[S1]

## 2. 紧凑基线在同一固定规则上更准、更快

同一冻结输入与计时协议的原始 comparison JSON 给出下表。场计时为 3 次重复、共 5,082 调用；step 计时包含 2,688 步。完整性扫描、预热与 Python 开销均有记录，OS cache 未清空；这不是独占、随机重复的通用性能排行榜。[S4]

| 实现 | 存储参数 | 场最大绝对误差 | 场中位延迟 μs | 完整 step 中位延迟 μs |
|---|---:|---:|---:|---:|
| 直接解析规则 | 源码常量 | 4.440892e-16 | 14.660 | 244.130 |
| compact | 1,438 | 5.364418e-8 | 11.950 | 241.065 |
| 0.1B 场 | 99,550,567 | 6.438806e-4 | 587.347 | 853.507 |
| 0.5B 场 | 498,550,119 | 2.712235e-4 | 628.3005 | 882.1405 |
| 1B 场 | 998,191,653 | 1.885320e-4 | 670.984 | 913.135 |

compact 检查点只有 6,392 字节（不含 manifest）。增大网格降低了它自身的插值误差，但仍比紧凑解析结构更慢、误差更大。故这些实跑支持“规则可以直接物化、可编辑并执行”，不能支持“越大越高效”或“依靠大参数数量获得语言能力”。[S4]

## 3. 编辑与保护是真的；外部任务收益仍不足

原三档的编辑是显式 LEARN head W[0,6] 加 0.0625，使 drive 增加 0.0625 × uncertainty。128 个独立坐标、64 步动力学、冷加载、冲突拒绝与回滚均有结果。以 1B 原始收据为例：只改变一个系数，保护约束秩 13，target_residual=0、retention_residual=0；drive 增量误差 3.834788e-9，真实状态最大变化 0.1063401784。其他 LEARN 通道及 CTRL 保持，最终精确回滚；external_actions_executed=false。[S1] [S5]

这里的 retention 是声明的线性端口保护，不是开放语言任务的知识保留或遗忘评测。之后的独立外部植物任务确有真实闭环仿真：16 场景 × 64 步、7 个独立进程比较臂，完整动作收费与植物回放被保留。旧版 1B 的平均总成本中，零动作 0.1711360163 优于 grid drive 0.2012090022 和 grid phase-state 0.3259385482；另外两档同样没有胜过零动作。[S1] [S6]

最新分支还包含新的预先冻结预算控制器，不能遗漏这个后续进展：新增 324 个持久化参数，组合模型 1,762 参数，在另一组 16 场景中平均成本 0.1680906696，零动作 0.1689762863，差 -0.0008856167（约 -0.52%）。但只有 **4 胜、12 负**，配对中位差 **+0.0306118456**。四个胜场全是常量目标；反转、切换和斜坡 12 场全负。相对旧 compact 确有改善，稳健优于零动作的 blocker 仍然开放。报告没有据此再次改权重、种子或阈值；完整五臂 CPU 5.420619 秒、编排墙钟 5.615753 秒，是归档单次运行费用。[S7] [S8]

## 4. 最新 event-state bounds 是另一套架构的有效条件界

新 direct_stem 将解析权重填入已有 HCSNStem：输入 [-1,1]^32，逐层四个真实 dense 矩阵，两维 renewal 状态 (b,a)，七组各四维数值探针。该套 0.1B/0.5B/1B 声明分别为 100,824,092 / 503,687,196 / 996,692,508 参数，不能与第一节四维场的实跑数量混同。[S9]

对该文给定的连续方程，
da/dt = 0.5 - (0.5+Hit)a，
db/dt = 0.75((3Call+9Put+4aHit)/16-b)，
当 Call/Put/Hit∈[0,1] 时，四个 box 边界的导数均向内，故精确连续流保持 (b,a)∈[0,1]^2。随后由物理边界范围 [-2.25,3.75]、有界 sigmoid gate、正交矩阵行范数与残差缩放，可得到文中理想实数界：

max|hidden| ≤ √32 + 0.00375√(LD) < 8。

三规模的理想上界约 6.244732 / 6.586370 / 6.826470。这个推导在声明的输入盒、初态、精确流和赋值结构条件下成立；不是未知 LLM 的端点反演定理，也没有自动涵盖任意浮点累计误差。head 偏离已编程坐标探针的界同样不是外部任务预测误差界。[S9]

固定 c0f 的 direct_stem 研究目录只有设计说明与构造资格文件。实际新增资格证据是 **37,212 参数、32 个 smoke 张量、3 项测试通过**，DCT 正交误差最大 1.088019e-14，F32 head/input 逆关系最大误差 3.105841e-8，分块赋值一致、RNG 未变。它本身不证明这套 dense event stem 三规模已完成数值/语义资格。说明中提到应另行保留的全规模 forward/编辑/GPU 证据，不能用第一节的四维场收据替代。[S9] [S10]

## 5. HIA 已推进到有界单 cell 的完整原生 phase

早期 HIA 结果确是 Q24 lerp 和 Call/Risk 双线性插值。但最新 hia_phase 另已实现有界 moving-implicit 单步：边界松弛、真实表格读取、32 次二分、recovery 和状态输出都进入 HIA Core v9 生成的原生代码；Python 只承担量化、域检查、缓冲区、FFI 和可选显式 sigmoid 预处理。[S11] [S12]

原生表 129×15×2、30,960 字节，ELF 21,912 字节。服务侧保留一个正常表格案例和一个 empty-table trap，并验证 native/VM 全缓冲区一致。baseline=candidate 为同一 ELF，结果 unchanged，因此没有性能提升证据。随后本地归档比较 7×256=**1,792 次 native phase**，独立浮点参考连续演化：最大 x 差 8.982329e-4、v 差 2.900142e-4、b 差 2.327365e-7；真实物理方程残差最大 4.965885e-5，table 方程残差最大 3 Q24 单位。禁止 Python oracle 后的 native 调用也通过。[S12] [S13] [S14]

因此“HIA 是否有用”已有一个具体肯定实例：承载受限数值域的实际求解内核。尚未证明整个三规模模型、dense event stem、完整角色 heads 或参数存储都在 HIA 中执行；没有全输入 native refinement 证明、连续域统一误差界、无限时稳定性或跨 ISA/GPU 资格。该 profile 的物理状态 (x,v,b) 也不是第四节的 (b,ready) renewal stem。runtime_slot_changed=false，不能写成已全局采用。[S9] [S12] [S14]

## 6. Cell owner 与参数场训练闭环仍有明确接口缺口

旧外部植物任务原始收据显式记录 production_cell_owner_integration_tested=false、global_ndu_advantage_established=false、semantic_generalization_measured=false。研究模型的冷加载、编辑和回滚并不等于真实 Cell owner 的普通请求经过 outcome→credit→candidate→evaluation→adoption→冷启动下一次使用的全链路。CELL_REQUIREMENTS 的生产集成描述引用的是其内部较早 beab 固定源；本追加没有把那些描述当作已独立刷新整个 c0f 生产入口的证据。[S6] [S15]

我另直接核对了 c0f 的 Rust PFT V1 源：恰好每个 logical owner 一片，owner 数 2..16，每片最大 64 MiB，仅 F32/F64，因此完整 F32 总容量最多 268,435,456 参数。0.5B/1B 的完整 F32 权重不能直接通过现有 V1 manifest；研究 V2 的多物理 chunk 序列化不等于 native owner 已有兼容 admission/decoder。该模块还明确只验证读取到的字节，不授予 activation 权限，也不证明边界求解数学主张。[S16]

对原目标的结论：可复用的已有成果包括直接规则赋值、受约束真实编辑、有界状态证明和原生 HIA 数值内核；尚未由这些收据闭合的仍是未知任务知识/权重的识别依据、强外部基线上的稳健收益、真实生产 owner 的学习与采用闭环，以及这些模型自身的多宿主训练效率。没有将其参数规模、研究 Cell 名称或原生执行成功转换成已证实的去中心化 LLM 训练。

## 来源身份

所有链接均固定到 c0f2ddbc9fc412f910709ca9ee6585d26336e1d5；Git blob 是内容身份。完整读取范围另保存在 HCSN_ADDENDUM_SOURCE_INDEX.json。S15 只用于其声明范围；S16 为本轮直接读取的当前源码。

| 来源 | 文件 | Git blob |
|---|---|---|
| [S1] | research/hcsn_foundation_20261227/RESULTS.md | e42813a15a89a7efe92a98cb6355031d408f4003 |
| [S2] | research/hcsn_foundation_20261227/results/build_report.json | f76bc5427171c0dd08b4eaeb15d177a8c0026f8c |
| [S3] | research/hcsn_foundation_20261227/results/qualification_summary.json | 061bfa86768f2845542fab3eb4fa133a18c2e3af |
| [S4] | research/hcsn_foundation_20261227/results/implementation_comparison.json | ad4d54a5eda1e7840da4ed6969b6e73651f0e3d9 |
| [S5] | research/hcsn_foundation_20261227/results/1B/edit_qualification.json | 95691f0d22c3c6216ea70580be8342c5813efd2b |
| [S6] | research/hcsn_foundation_20261227/results/cell_task_1B.json | acb79887b62ed6793c1b750fe671d43ef6acce0e |
| [S7] | research/hcsn_foundation_20261227/BUDGET_CONTROLLER_RESULTS.md | 12bfcd68f6e21f668e769394b0ab20aa663f4d5a |
| [S8] | research/hcsn_foundation_20261227/results/budget_controller_result.json | ac8e7d7df5c1214249dad8a98fed753f717be4b1 |
| [S9] | research/hcsn_foundation_20261227/direct_stem/DESIGN_AND_PROVENANCE.md | 8bc6b5585a35c9e06f6f2109b421bdae647e2daf |
| [S10] | research/hcsn_foundation_20261227/direct_stem/CONSTRUCTION_QUALIFICATION.json | dd95e3f2467f44e4a4634f823b048958d80bb721 |
| [S11] | research/hcsn_foundation_20261227/hia/README.md | 674dd3c694d93e40f3f2c06cc3438e73359fda63 |
| [S12] | research/hcsn_foundation_20261227/hia_phase/README.md | a47cf7528ed9945776830a7cd9eac1faf5864efa |
| [S13] | research/hcsn_foundation_20261227/hia_phase/NATIVE_SUMMARY.json | ddf85bd73b0b9ff594cce46f68e472ae649c282f |
| [S14] | research/hcsn_foundation_20261227/hia_phase/LOCAL_TRAJECTORY_QUALIFICATION.json | 59b414a166eb6dc3f7201719cd19f0b493ff9621 |
| [S15] | research/hcsn_foundation_20261227/CELL_REQUIREMENTS.md | 1c6560a78bc0a13e2ee73ff7b1ba99b5f66499c5 |
| [S16] | codex-rs/hepta-learning-artifacts/src/pft_parameter_shards.rs | 0d85e9f710ca1d6f7f1244eb573aebee4f4b9c1c |

[S1]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c0f2ddbc9fc412f910709ca9ee6585d26336e1d5/research/hcsn_foundation_20261227/RESULTS.md
[S2]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c0f2ddbc9fc412f910709ca9ee6585d26336e1d5/research/hcsn_foundation_20261227/results/build_report.json
[S3]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c0f2ddbc9fc412f910709ca9ee6585d26336e1d5/research/hcsn_foundation_20261227/results/qualification_summary.json
[S4]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c0f2ddbc9fc412f910709ca9ee6585d26336e1d5/research/hcsn_foundation_20261227/results/implementation_comparison.json
[S5]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c0f2ddbc9fc412f910709ca9ee6585d26336e1d5/research/hcsn_foundation_20261227/results/1B/edit_qualification.json
[S6]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c0f2ddbc9fc412f910709ca9ee6585d26336e1d5/research/hcsn_foundation_20261227/results/cell_task_1B.json
[S7]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c0f2ddbc9fc412f910709ca9ee6585d26336e1d5/research/hcsn_foundation_20261227/BUDGET_CONTROLLER_RESULTS.md
[S8]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c0f2ddbc9fc412f910709ca9ee6585d26336e1d5/research/hcsn_foundation_20261227/results/budget_controller_result.json
[S9]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c0f2ddbc9fc412f910709ca9ee6585d26336e1d5/research/hcsn_foundation_20261227/direct_stem/DESIGN_AND_PROVENANCE.md
[S10]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c0f2ddbc9fc412f910709ca9ee6585d26336e1d5/research/hcsn_foundation_20261227/direct_stem/CONSTRUCTION_QUALIFICATION.json
[S11]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c0f2ddbc9fc412f910709ca9ee6585d26336e1d5/research/hcsn_foundation_20261227/hia/README.md
[S12]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c0f2ddbc9fc412f910709ca9ee6585d26336e1d5/research/hcsn_foundation_20261227/hia_phase/README.md
[S13]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c0f2ddbc9fc412f910709ca9ee6585d26336e1d5/research/hcsn_foundation_20261227/hia_phase/NATIVE_SUMMARY.json
[S14]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c0f2ddbc9fc412f910709ca9ee6585d26336e1d5/research/hcsn_foundation_20261227/hia_phase/LOCAL_TRAJECTORY_QUALIFICATION.json
[S15]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c0f2ddbc9fc412f910709ca9ee6585d26336e1d5/research/hcsn_foundation_20261227/CELL_REQUIREMENTS.md
[S16]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c0f2ddbc9fc412f910709ca9ee6585d26336e1d5/codex-rs/hepta-learning-artifacts/src/pft_parameter_shards.rs

