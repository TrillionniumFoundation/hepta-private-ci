# HCSN 动态干细胞研究基座

用户日期：2026-12-30（America/New_York）。本目录交付实际权重、完整动态消费者、HIA 状态算术、直接赋权修订和运行证据。

## 架构与实际范围

复用已有双状态 renewal HCSN，加入 15 模正谱 theta 记忆、显式事实槽、隔离读出和版本化状态管理。模型为 2 层、宽度 64、32 维显式数值输入、28 维输出，实际保存 **37,380 个 F32 参数及 30 个 F64 记忆参数**。

参数由确定性构造和明确知识规则填写；受保护读出编辑另调用已有线性代数求解器，全程不调用 BP。它是后续基座机制的小型可执行研究模型。多模态语义、真实电脑手机执行、生产 CellKernel 接入和自主 RSI 仍待完成。

当前第 0 维已经是识别后的成功、失败或缺失回执；它不是原始图像、语音或语言理解。部署消费者不调用外部 LLM。

## 本轮实现

- model.py：不可变参数、core/model 身份、完整 b/ready/theta 状态、事实槽、有限数值检查及 F32 实存后的保护编辑核验。
- owner.py：原子事件提交、请求去重、旧会话锁版、新会话选版、完整状态分裂、独立实例隔离、采纳、回退与撤销。
- replay_with_active：核心变化后重算全部保留输入，包括分裂时继承的祖先前缀；历史损坏或不兼容时撤销整次迁移。
- affine_step.hepta / hia_kernel.py：真实 HIA 编译的 binary64 仿射更新，执行 b/ready 和 theta 模态更新。
- task.py / qualify.py：人工直接赋权候选、独立状态机基线、进程中断恢复及最终 NPZ 冷进程消费。

已有 policy_head_v9、policy_recover_v9 已解决有限命令头的锁版和 Rust 恢复。本目录补充当前完整动态状态和事实槽的联合验证，不将已有版本管理重新计为新发现。

## 实测任务

任务要求保留最后一个非零回执，末端输入完全相同。动作是 retry、done、abstain。随机数只生成测试干扰，不生成模型权重。

| 组别 | 案例 | 解析父版 | 手改阈值 | 精确事实槽 | 实际运行状态机 |
|---|---:|---:|---:|---:|---:|
| 开发 | 60 | 51 | 60 | 60 | 60 |
| 初始留出 | 120 | 63 | 110 | 120 | 120 |
| 长间隔 | 60 | 20 | 24 | 60 | 60 |
| 冲突回执 | 60 | 26 | 54 | 60 | 60 |
| 新实例确认 | 180 | 76 | 106 | 180 | 180 |

首四组影响了精确记忆修订；最后 180 例使用新种子，但仍是同一任务家族。两次修订均没有丢失这些案例中旧版正确项，另外 24 个读出坐标最大差异为 0。

最终 ACT 只读取事实槽、缺失标志和常数。连续 HCSN 完整执行，但最终动作不依赖它，状态机也全对。因此该实验验证已知合同内的记忆修复与状态管理，不证明通用语义或跨任务泛化。

阈值和事实槽由人工直接编程。Stem.edit 的保护求解器在独立真实数值 CTRL 测试中执行，并非本表收益来源。

## 联合执行

结果见 JOINT_RESULTS.json、PROFILE_REVIEW.json、INDEPENDENT_NUMERICS.json、HIA_KERNEL_QUALIFICATION.json。

- 24 步完整轨迹的 316 个连续状态、全部输出和特征与 NumPy 逐位相同；HIA 导出函数实际调用 9,024 次。
- 测试子进程在插入未提交事件后被 SIGKILL，返回 -9；4 个会话恢复后继续 64 次事件，与连续运行完全一致。
- 核心变化时拒绝直接续接旧状态，完整重放后建立新会话。回退后下一新会话实际消费父版。
- 最终 NPZ 在新 Python 进程经 Stem.loads、Owner.register、数据库模型读取、Owner.step 执行 24 次事件，输出及完整状态摘要与当前进程重读结果相同。
- 20 项 owner/migration 集成测试与 4 项配置/数值边界测试全部通过，包括 Owner 在事件哈希前拒绝复数，且非法请求不改变完整数据库状态。
- 独立 HIA 算术测试执行 41,248 次正常原生调用，另有 16 项原生非有限输入拒绝控制。
- 1,972 组系数域检查全部通过；165 组 100 位矩阵指数最大误差 1.11e-16；630 组原 ODE RK4 最大误差 5.56e-15。
- 另执行 12,480 次真实 NumPy 前向审查整网状态依赖与长期轨迹。人工有限权重压力例普通最大范数首步放大 2.595408 倍，默认模型两条 768 步轨迹的 renewal 差降至约 2.22e-15 和 4.22e-15。
- 同一合法首层通道存在相邻 F64 固定点，差为 2^-54；NumPy 与 HIA 均保持该差，否定将理想实数收缩直接等同于浮点实现的严格遗忘。

optimizer_steps=0 和 gpu_calls=0 是由执行源码支持的方法声明，不是独立运行时计数器。按 AGENTS.md 在 codex-rs 执行 just fmt 的尝试因部分快照缺少该目录而返回 FileNotFoundError，收据明确未通过该门。本目录没有修改 Rust 文件。

## 权重与固定依赖

hepta_hcsn_leased_stem_v1.npz 为 156,746 字节，SHA256 为 a6033e935f82dbb06b7c54c66f9ec9e7103404314e0f5670a09ebcc216f5614e。

模型身份：e83a67a5ec847e38e0595704aff7414819d22361c7f9149effc23916045c0173。

环境为 Linux x86-64、Python 3.12、NumPy 2.3.5；独立数学审查使用 SciPy 1.17.0、mpmath 1.3.0。运行身份绑定源码、NumPy、机器类型和字节序，改变后需重新生成版本。

8 个原依赖固定于 hepta-private-ci 150d86734f323326bdee2cc64099614ad49a31c8，精确 blob 和 SHA256 见 SOURCE_DEPENDENCIES.json，本轮没有修改原文件。HIA 编译器固定于 Hepta 809f3523b585a33f2229db941de052cce9b35be8，编译器与 binary64 参考源码指纹在构建时核验。Python 承载编译器并直接输出机器码，C driver 只链接对象，本轮未使用自举编译器。

## 重运行

从完整 hepta-private-ci 根目录执行，Hepta checkout 必须符合固定版本，输出目录须为新目录：

```bash
OPENBLAS_NUM_THREADS=1 python3 -m unittest \
  tools.hcsn.leased_stem_20261230.test_owner \
  tools.hcsn.leased_stem_20261230.test_migration \
  tools.hcsn.leased_stem_20261230.test_profile -v
OPENBLAS_NUM_THREADS=1 python3 -m tools.hcsn.leased_stem_20261230.independent_numeric_review
OPENBLAS_NUM_THREADS=1 python3 -m tools.hcsn.leased_stem_20261230.network_stability_bounds
OPENBLAS_NUM_THREADS=1 python3 -m tools.hcsn.leased_stem_20261230.network_stability_check \
  --output /tmp/hepta-hcsn-network-stability.json
python3 tools/hcsn/leased_stem_20261230/test_hia_kernel.py \
  --compiler-root /path/to/Hepta --output /tmp/hepta-hcsn-native-fresh
OPENBLAS_NUM_THREADS=1 python3 -m tools.hcsn.leased_stem_20261230.qualify \
  --native-build /tmp/hepta-hcsn-native-fresh --output /tmp/hepta-hcsn-joint-fresh
```

消费交付权重：

```bash
OPENBLAS_NUM_THREADS=1 python3 -m tools.hcsn.leased_stem_20261230.qualify \
  --worker artifact \
  --artifact tools/hcsn/leased_stem_20261230/hepta_hcsn_leased_stem_v1.npz \
  --native-build /tmp/hepta-hcsn-native-fresh --result /tmp/hepta-hcsn-artifact-result.json
```

独立复跑相邻 F64 固定点的 HIA 原生见证：

```bash
python3 -m tools.hcsn.leased_stem_20261230.native_f64_witness \
  --build-directory /tmp/hepta-hcsn-native-fresh \
  --output /tmp/hepta-hcsn-native-fixed-points.json
```

该见证实际执行两条通道轨迹各 100 步、400 次原生导出函数调用；它不代替完整模型的原生化。

显式核心编辑预算的独立小面板：

```bash
OPENBLAS_NUM_THREADS=1 python3 -m tools.hcsn.leased_stem_20261230.core_edit_bounds \
  --output /tmp/hepta-hcsn-core-edit-bounds.json \
  --proof-source tools/hcsn/leased_stem_20261230/CORE_EDIT_BOUNDS_ZH.md \
  --execution-context 'local independent rerun'
```

`CORE_EDIT_BOUNDS_ZH.md` 将单步状态差异 D 展开为实际存储矩阵与偏置差，
使用两版共同的乘权范数和收缩常数。`CORE_EDIT_BOUNDS.json` 的新增运行实际在
desktop 隔离目录执行 25 对、50 次完整 NumPy 前向，5 项检查通过；执行回执见
`CORE_EDIT_EXECUTION.json`。该次 Python 3.12.3、NumPy 1.26.4、SciPy 1.17.0 的
运行身份与此前 NumPy 2.3.5 的权重身份不同，不能混用旧状态或旧身份。

计算结果保留松界：拟议 1e-8 微改的第二层未截断界约 1.28331，单位盒截断后为 1；
换回普通坐标的长期表达式约 7963.58，已比盒直径更松。公式有效性不等于实用精度。
最后层仅改 out.bias 的负对照，全部连续状态差为 0，实际读出最大差约 0.01451315；
因此状态漂移与旧行为保持必须分别验收。这里的普通 F64 公式评估和有限前向样本
不构成全域向外舍入界，也不覆盖改变 theta 谱或外部环境反馈的任意编辑。

## 数学与后续接入

MATHEMATICS_ZH.md 给出单元不变域、同驱动收缩、正记忆与有限保护条件。NETWORK_STABILITY_ZH.md 进一步利用层块下三角依赖，给出交叉增益的显式上界和有限 renewal 整网的实数加权收缩证明，并分析统一受限编辑族、核心改变的条件性状态漂移预算及浮点误差条件。

Renewal 的内部事件时长与 theta 外部 elapsed 是不同的时钟；elapsed=0 仍推进 renewal。Theta 加入逐事件严格收缩需要 elapsed 的统一正下界；累计 elapsed 发散则足以得到同驱动的渐近遗忘。精确事实槽、元数据、环境反馈和任意自编辑不包含在该收缩结论中。

默认两层模型的保守符号界用普通 F64 估算得到 rho≈0.97531、K≈1270.02、epsilon≈9.72e-6、q≈0.987655；换回普通范数的前置常数约为 102,877。这不是向外舍入的数值证明，也不是实测恢复速度。完整证明、独立审阅、有限诊断和实际 F64 反例均已保留。

HIA 原生范围为状态仿射算术，指数、矩阵投影、读出、事实规则与事务仍在 Python/NumPy/SQLite。日志随事件增长，递归状态固定大小不意味着整个系统恒定存储。

当前 Owner 为每个模型身份保存一个完整 NPZ BLOB，head-only 版本也会重复存储核心。本次 SQLite 3.55.0 连接的 SQLITE_LIMIT_LENGTH 为 1,000,000,000 字节；尚未实现大权重的内容寻址分片、共享核心和增量存储。0.5B/1B F32 的全量快照不能据此宣称已接入该消费者。

下一项能力实验应让 HCSN 连续状态对未见组合任务具有可测因果贡献，并与冻结/删除连续状态、精确状态机、键值表及其他序列模型对照。之后仍需真实观测、独立未来任务、生产 CellKernel、实际执行器及部署系统自身的候选生成与验证。当前 evaluator 是可信研究协议，owner 提供版本与状态基础设施。
