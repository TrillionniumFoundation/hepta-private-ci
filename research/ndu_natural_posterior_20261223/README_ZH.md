# 自然四模态完整树的公开历史后验接口

本目录把已存在的八条自然模型 occurrence law 转为按**完整可见历史**分组的条件模型。它接在 `ndu_natural_model_law_20261223` 的冻结转换器之后，不修改生成器、训练方案、自然样本、11 源独立审阅器或原 occurrence law。当前资格只使用独立标准库合成媒体和完整树；没有读取真实自然输出、重新跑模型或评价训练效果。

## 接口与身份

`build_posterior(laws)` 接收原顺序的八个不可变 `EnumeratedJointLaw`。八个先验固定为精确 `Fraction(1,8)`；同一批次、原审计、原包、checkpoint、entry 和核心源身份必须一致。cohort、prior 及目标来源都进入全局模型身份，作为条件模型的出处绑定。`model.actor_inputs(public_id)` 则只返回 `ActorInputs(history, observation)`，不提供 context、隐藏 sign、目标、cohort 或 model 标签作为 actor 特征。`PublicDecisionState` 的身份字段用于模型表寻址，与实际 actor 输入类型分开。

`model.predict(public_id, action)` 返回包含原奖励和原后继配对的不可变条件原子。`conditional_table(model, public_id)` 先按完整原始 source law 重建核对，再返回全部五个候选动作；不接受少动作子集。全部 648 个来源条件原子及其私有 provenance 都保留，质量和费用不会先被平均成一个标量。

输入仍依赖先前原包审阅的真实性。此接口核固定 core 源码，并核每条 law 与其保留树字节一致，不重新认证原 archive、checkpoint、processor 或神经头。未来真实接线必须继续使用冻结原包 reader 和已审 driver，不能把任意自填的“audit passed”元数据当作原件证明。

## 后验与公开历史

原动作概率依赖完整公开历史，在对同一完整历史条件化时，之前的 actor 因子相消。根来源的未归一化质量是 `1/8`，一次隐藏创新后的来源质量是 `1/16`。再除以同一完整历史下全部来源质量得到后验，始终使用 `Fraction`。三个 context 同属一个根组时后验就是 `1/3`；两个隐藏 sign 产生完全相同可见输出时，六个来源仍各占 `1/6`。没有把这些模型概率伪装成独立样本次数，也没有量化为 Q32 概率。

分组键保留根状态、mask、已执行动作和可见 emission 的完整历史。当前 latent 相同并不允许合并不同根或不同 emission；隐藏 sign 相同或不同也不会单独成为可见状态。原公开历史 digest 若把两种不同完整历史指为同一历史，接口拒绝。各组的当前 actor observation、原 F32 policy words 和五动作计数也须一致。

这里能使用普通物理后验，是因为原模型所有中间回报都为零，全部联合质量和完整费用在终端一次结算。若将来引入不可见的中间风险回报，需另定义风险信息状态；本接口不覆盖那个模型。

## 无损固定 actor 投影

先将第一次转移汇总为公开 child 的到达质量，再乘该 child 的 actor 概率及后验条件原子。不能保留每一条 incoming 隐藏来源再接上整个 child 后验，否则会人为增加跨 context 的伪路径。

构造器逐项核全部 584 个原 `(tree, leaf)`：质量必须等于原计数除以 8192，且奖励、有符号 Q32 值、完整路径、四个 payload slot 和未用预算均与原树一致。不是只比总期望。终端共享一个公开吸收态，但原 source、输出 cache 和剩余预算继续保存在私有记录里；终端 continuation 为零。完整费用只扣一次，仍是原来的 `10/64、15/64、19/64`；其中没有附加 phase 的真实计算费用。

## 可复核资格

使用新目录运行：

```bash
python -B qualify_posterior.py --output /new/private/synthetic-output-directory
```

首次 15 项资格的 source manifest 为 `3be34934c5aa1a481b2e26a075fad91c24fd6a8e001407808a244beadaef9128`，15 项第一次执行全部通过。原 8 个源文件、manifest 和原回执保持原字节，分别见 `history/before_terminal_deep_types_3be349` 与 `evidence/synthetic_v1`。资格器保存完整冻结 core、11 源 reader 与既有标准库媒体 fixture，以及全部生成的合成媒体、目标、树、后验模型、负例和完整失败前缀。首次执行结果以 `QUALIFICATION.json`、原 stdout/stderr 和进程退出状态共同判断，存在 `FINALIZATION_FAILURE.json` 则必须拒绝成功。底层写入失败无法保证能再写出失败标记，因此仅靠残留的单个 JSON 不能证明完成。

15 项固定资格覆盖 3/3/2 根组、`1/3` 和 `1/6`、sign 输出碰撞、latent 相同但历史不同、全部五动作、648 个条件来源及 584 叶逐项投影、一次终端费用、无私有 actor 字段、完整有序 cohort、伪造跨根 digest、嵌套不可变类型以及改目标后模型身份变化而 actor 输入不变。两组各八条树确实执行标准库媒体/tree 检查；archive、checkpoint、runtime 和完整审计外围身份是明示 mock，没有把它们叫作真实科学审计。

随后 peer 发现一个首轮未覆盖的类型缺口：手工构造 `ProjectedTerminal` 时，path 和 payload 的外层虽是 tuple，内层仍可能藏 list。新版本仅补精确路径语法和元素类型：剩余预算 2 对应 `('STOP',)`，1 对应 `(action, sign, 'STOP')`，0 对应 `(action, sign, action, sign)`；action 为 exact int 0..3，sign 为 exact int ±1，四个 payload slot 为 exact int 0..75。原后验构造、Bayes 更新和投影实现不变。新 `qualify_terminal_types.py --prior-originals evidence/synthetic_v1/qualification_originals.zip --output /new/private/focused-output-directory` 单独运行 6 项定向检查，并让原先保存的 584 条终端值逐项通过新 guard；不重跑旧 15 项、posterior、codec 或神经模型。当前 `SOURCE_MANIFEST.json` 绑定这一修正版本，不能用旧 15 项回执冒充新源码的完整重跑。

这一步提供可见信息状态与条件模型的具体接线。它不执行数值 Bellman 备份、不训练 actor、不证明该表中的自由决策可由共享神经 actor 实现，也不证明已有自然模型的质量收益。对某个固定 cohort 的目标知情奖励表尤其不能直接当作可部署的推理策略。
