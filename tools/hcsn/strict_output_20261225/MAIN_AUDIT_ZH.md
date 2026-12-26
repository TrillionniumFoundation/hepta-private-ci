# main 583079ad 的只读依赖与 WSP/HIA 增量审计

审计使用 `git ls-tree` / `git show`，没有 checkout、覆盖工作区或修改 Rust。固定旧端为 `59031e4f17081770275c27619b8ca7d8d5ef52ab`，新端为 `583079ad13a8a8359771a5115ea927cf1f196b48`。结构证据见 `evidence/main_migration_audit.json`。

## 1. 旧 paired 代码被删除，没有同字节迁移

差集是 635 新增、390 删除、0 修改。390 个删除文件恰好构成整个 `tools/hcsn/paired_renewal_20261225/`；这些旧 blob 在新 main 的任意路径均无同字节副本。`event_clock.py`、`spike_bins.py`、`clock.json`、`active/price_targets.py`、`active/acoustic_model.py`、两份 enroll 登记和 `active/guarded_write.py` 也没有同 basename 路径。不能把这次变化解释为该目录迁移。该检查不等于否定新目录具有不同实现的相关思想。

635 个新增文件全部在 `research/wsp_continuation_20261225_3b67/`。本次差集没有 Rust 更改，因而不能据此声称旧 HCSN 生产入口已接入新的学习方法。概率目标与守恒编辑模块属于本研究分支的 829c8f4 基线，当前 main 也没有对应旧路径。

## 2. 实际复现入口固定对象，不依赖 main 目录偶然存在

预处理和 teacher 固定59031e4；完整目标域基线及 `polytope.py` 固定829c8f4。`prepare_dependencies.py` 将这些对象恢复到新隔离目录，核对 blob 与 SHA256，并复制当前研究模块。它不切分支、不恢复 main 已删除的工作树、不修改其它项目。缺少对象时须先使这些固定提交可读，不能换用任意最新实现。

```bash
python tools/hcsn/strict_output_20261225/prepare_dependencies.py --git-repository /path/to/repo --out /fresh/replay
```

之后使用输出的 `module_root`、`baseline_root` 和 `preprocessing_root`。小型核查从隔离模块运行；真实面板须另外完成冻结原数据/6数组/27基线验收。该路径解决依赖可恢复性，不代表重跑数据或生产能力已经发生。

## 3. 新成果可集成部分及其界限

下列路径均相对 `research/wsp_continuation_20261225_3b67/`，读取版本为583079ad。

| 来源 | 已有证据 | 对本严格编辑器的意义 |
|---|---|---|
| `rn64_primitives/README.md` | 480 固定 finite binary64 加/乘/dot53 案例，960 Core + 960 native 观察；逐步 RN、无 FMA | HIA 具有真实的确定性标量算术原语，可考虑后端实现；没有 QR/SVD、通用 QP、SciPy/BLAS 归约等价或960维读出运行证据 |
| `formal_quality/PUBLIC_RESULT.json` | 两 session 的216 owned，stage拒绝、inverse接受；0新模型/训练，production_adoption=false | 可借鉴来源绑定、质量角色、费用与拒绝态；该质量门不是本 SHD 编辑的泛化质量证明 |
| `formal_transaction/PUBLIC_RESULT.json` | q1 wire失败保留，q2实际patch/quality/inverse链通过；实际 native 字节被消费并恢复9988B；production_eligible=false | 参数产生、实际消费、质量拒绝与补偿回滚已有具体合同参考；不等于跨存储ACID、完整Python崩溃恢复或生产部署 |
| `lsq159_regret/REGRET_PROOF.zh.md` | 固定终端/同law下分数误差到策略regret的条件推导，明确编译Gram误差、真实推理误差、支持与访问权重 | 支持把求解证书与任务质量分开；不能把本模块平方损失 gap 转换为 SHD 分类或全模型训练保证 |
| `lsq159_preparation/ANALYTIC_QUALIFICATION_RESULT.json` | 159坐标固定编译二次型的直接求解/Adam组件资格；real_candidate_fits=0、real_worlds=0 | 可借鉴共同约束乘子与原始输入身份检查；这份结果不是新的真实世界训练收益或通用 BP 替代证据 |

特别地，RN64 已完成结果只含加、乘与固定53维归约；文档明确不含 native division、完整优化器和主机归约顺序等价。不能直接给当前 NumPy/SciPy 求解器贴上 HIA-native 标签。

## 4. 是否改变本轮前提

需要更新的前提是 HIA 后端和参数事务链已有更具体的实测组件，不再只是设计设想；因此后续接入可以围绕明确的字节、舍入、owner与质量合同开展。没有变化的前提是：support约束不能约束未见query，保护分数不能代替任务保持，直接求解近最优不等于任务质量更高，组件资格不等于端到端训练提速。本轮 SHD 的负质量结果必须独立保留，不能被另一个任务的 HIA 运行成功覆盖。
