# B56：从现存数值接口到全模态全局NDU训练/推理的最小接点

## 本批新增结论

现有代码同时具有窄模型的真实权重加载与forward、五个Hepta crate的shadow组合、provider/memory的产品调用和持久owner约束。缺口落在这些具体边界之间，不能只靠把CNS utility字段命名为NDU来接通。

此处关于当前四输出研究树的背景引用B55已冻结GOAL `f040100daa51f1dae02e2d04dcf0f8853d06c986` 和其中B43/B54已审证据：每叶已有完整四输出、最多两次refine及joint mean/min。B56没有重跑或修改其任何成绩、失败、UNKNOWN或fullθ验收，不把旧fixed-law upper移用于另一参数类。

## 1. 原始输入与encoder初值

| 现有接点 | 精确证据 | 剩余代码合同 |
| --- | --- | --- |
| 原始8×2 pen坐标→窄模型 | pen_phase_reader/src/main.rs Git `c7f20c58748e950ba6cd55e512672c3285c519ff` 28–69；src/lib.rs Git `1bde6ac05c523b0c92aa14224266df9ad77e84a1` | 这是实际数值输入，只有pen域；不得冒称四模态encoder。当前模型需自己固定media/预处理、embedding版本、mask、shape、dtype和来源receipt。 |
| 产品文本/历史输入 | memory_provider_policy.rs Git `e3650ed651445b45448ed0afe6d11017d9f7824f` 234–341；external_session_observation_rpc.rs Git `a37fecae720a8affb6424d36d225311f6132507c` 277–347、372–520 | 文本导入、provider Memory request和训练资格分开。输入owner拒绝/来源revocation/关闭memory mode仍须被训练consumer尊重。 |
| 研究bank/adapter | B55 GOAL的既有研究映射 | cached embedding必须标明；联合encoder训练须有真实encoder参数、forward调用和对应梯度。encoder输出支持Markov控制还需对未来转移/奖励充分，否则扩history或belief。 |

最小适配对象应明确原始input identity、encoder/preprocessing revision、状态张量、可用模态mask、预算状态和owner来源。它的构造必须由现有真实输入consumer完成；不能从仅有metadata/model slug推出数值初值。

## 2. Forward、反馈与梯度不能只接推理ABI

pen model src/lib.rs与ATen包装确实提供load→predict；C++ callee Git `18f21d425a4dd8812c2fdf784de18cd690c33dbf` 12–67全读，固定2664参数、InferenceMode、单线程和中间/末端finite检查。其功能正确性范围是窄模型inference，源码并未导出训练gradient或当前多模态decoder。

当前研究模型的后继产品适配应消费同一forward状态、机会核、停止与decoder反馈定义，并对照其现有实际输入/weights固定一次普通forward parity。若走训练接口，需要显式保留可微graph及训练参数集合；不能仅删除旧reader的InferenceMode就称完成全局NDU训练。hard codec/离散allocation与连续代理的导数仍必须使用各自已冻结合同。

## 3. 从外供utility到递归NDU evaluator

CNS reference Git `eb2a7fab89816f4cc439d7b99d7e96ccec54fd60` 260–270的select只按expected_utility、resource_cost、hard_vetoes排序；HomeostasisController 143–159也只是priority/floor/desired分配。Lane F Git `0f50f0f56b0fc0af3a993aefccf0449a65c3d51a` 115–205的utility=10和parameter delta=1均为固定fixture。它们没有从当前四输出和law计算recursive NDU。

最小桥接需要在进入decide/compose之前提供真实evaluator输出，并绑定：

1. utility profile、尺度、成本重复扣除规则和终端joint评分；
2. 当前initial/hidden state、预算、action含义、law/机会核、停止时点；
3. 各modal quality与hard constraints的实际测量来源；
4. 数值精度/rounding、continuous surrogate与离散执行的区别；
5. evaluator/gradient/checkpoint lineage，使相同标识对应相同计算。

WSP native_belief/gain/endpoint reserve只能为各自给定law、固定DAG或保存scalar提供条件数值结果；它们不能替代上述真实evaluator，不允许将“概率变好”“reserve严格正”直接写成当前全局NDU训练可行。

## 4. 动态output portfolio与资源执行

现有研究叶子已有四输出，后继动作要明确它改变的是模态refinement、计算预算、decoder步骤、停止还是执行顺序。概率分配、共享权重和真实联合输出是不同对象；固定action law的最优性或局部候选改善不能自动推广到全参数网络。

authbus_quota_reservation（migration0002/0004）提供真实amount/unit、reserved/consumed、dispatch/indeterminate/terminal状态。operations ledger/outbox/destination dedupe提供cross-owner执行及same-transaction约束。可将最优控制的拟议成本送到现有owner准入，再按实际receipt结算；不能用控制器内部预算估计覆盖真实资源资格或把UNKNOWN释放成成功。

最小接线应让“规划动作→owner准入→实际forward/decoder→成本与quality receipt→状态更新”逐段有typed consumer。递归NDU evaluator消费实际观测状态与同一成本定义；terminal Φ和stage cost不能重复扣。仅有quota表不产生Merton式最优分配或协方差估计。

## 5. 权重更新与冷加载

Lane F plasticity调用只生成proposal，没有选artifact/部署writer。pen loader只读其自有窄模型参数。产品review入口model_info是provider metadata，memory/reset处理文本文件与DB行，authority/replay checkpoint是协议恢复前沿，均不能充作当前θloader。

最小训练提交合同应包括真实baseline/候选θ、训练参数集合、optimizer状态（如需恢复）、encoder/decoder版本、数据与效用profile、原门结果和失败不采用行为。训练consumer输出候选，独立selector/loader按现有资格边界采用；冷加载后以实际forward和原dtype/codec核对。仅candidate id、artifact digest或loader角色名称不构成执行证明。

本批未修改production loader，不为已有F55资源owner修复再造另一候选；由ROOT统一实际门和发布。

## 6. Hepta cell与HIA的本批可证范围

| 本批可见接口 | 可复用内容 | 尚缺证明 |
| --- | --- | --- |
| SparseTick / checkpoint / plasticity proposal | typed跨crate组合、trace与无authority shadow | 当前数值state和全部训练参数接入、真实质量/梯度consumer |
| pen Rust/ATen ABI | 固定模型load、批量forward与错误状态 | 当前四模态算子语义、autograd/adjoint、后端逐算子一致性 |
| wide_dyadic与reserve | exact finite字解释、整数有界算术、失败前缀 | tensor/model执行、运行时profile及all-row模型前提 |
| authbus/operations/qualification | owner、lease、fence、终态和不可变来源 | 将真实NDU计划/数值artifact绑定到这些产品接口 |

本批没有HIA调用源的实际集成证据，也没有启动HIA或重放未决操作。后端支持应继续按ROOT已有真实算子回执逐项绑定，语言存在、C ABI存在或exact primitive存在不能单独表示完整模型已可运行。

## 7. 建议的有限正常回归边界

这些是后续实现的验收需求，不是已写/已运行测试：

- 同一固定合法input/encoder版本/θ的真实load→forward parity，并区分cached initial与当次encoder调用。
- 同一小合法多输出law由训练evaluator与推理evaluator给出一致profile/成本/停止语义；不更改现有hard constraints。
- 合法参数更新产生新θ且冷开loader实际消费它；旧失败、拒绝与未知状态保持，未采用候选不进入current。
- 资源准入、正常完成与成本结算使用已有owner/fence；正常取消只按已观察终态回收，不能把abort请求当完成。
- product memory的scope、mode、输入owner资格与撤销在训练数据consumer处仍有效。

B56只完成静态源审计；候选覆盖2,793、正式前驱2,743，两个数字不同。下一批固定359,877字节50路径继续找真实数值callee和memory/state/runtime consumer，不将接口名称或报告数量当产品闭环。
