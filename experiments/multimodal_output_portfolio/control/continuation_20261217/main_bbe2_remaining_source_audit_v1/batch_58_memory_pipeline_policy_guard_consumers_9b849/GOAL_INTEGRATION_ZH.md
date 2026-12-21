# B58：全模态 encoder → forward → NDU → output portfolio 接线核对

## 本批确认和保留的事实

文本持久记忆确实调用真实模型与ThreadManager；数值资格库也已有explicit IR→浮点操作→条件DAG证书。前者持久化文本摘要，后者验证给定有限图和数值前提；不能仅凭接口命名认定全模态共享参数训练已经接通。

这是固定9b849源码的静态结论，不新增科学运行。此前B43及后继科学线已确认“每叶完整四输出、joint mean/min评分、至多两次refine”，本批保留该事实，不把“产品接线未证”改写成“原科学模型只有单输出”。初值消费预编码bank embedding+mask、adapter训练和基础encoder是否联训须分别报告的边界也保留。继承映射见B57 GOAL blob `628eabc388a576a02c561aad6795c6507316c8f1`；本批没有重执行或重评该科学模型。

## 可核验的 producer / consumer 映射

| 目标环节 | 本批真实producer/consumer | 已确认 | 最小剩余连接 |
|---|---|---|---|
| 原始输入成为状态 | memory phase1读rollout，runtime发模型文本请求 | 对文本历史有实际消费调用 | 不是原始音频/图像/视频encoder，也未给数值初值或充分状态证明 |
| 条件/初值 | MemoryStartupContext持有thread、provider policy、config/source；lowering收最多3个原IR input | 两种输入合同明确 | 当前encoder/bank输出需映射统一State tensor、mask、预算、history/belief；encoder存在不推出Markov |
| forward | stage1 ModelClient stream、stage2子线程；machine基本标量算术 | 文本模型推理和有限local op源码确实存在 | 尚无本批证据把该circuit绑定四输出实际forward；tanh/softmax/decoder/反馈和dtype次序需保留 |
| 全局递归NDU | 本批guard是线性有限weighted DAG，coupled做同动作差值消去 | 条件residual/value误差递推有代码 | 必须接原非线性utility、组内条件law/组质量、inverse和动态控制，不能换成线性期望 |
| 动态多输出选择 | exact guard逐节点独立动作；terminal permutation仅末端二分类 | 有固定图policy比较和稳定tie | 共享θ可实现类、跨模态联合质量、动态预算与成本须保持；自由oracle不是共享类最优 |
| 权重训练 | pipeline存raw_memory/summary；point证书只读ideal/word | 这些模块没有隐藏数值optimizer | 参数/gradient/optimizer/update/admission需实际调用接线；文本写入不算梯度更新 |
| checkpoint/冷恢复 | phase2 Git baseline、DB watermark、lease | 可协调文本产物持久责任 | 不等于θ/optimizer checkpoint；架构/参数序列与合法load、cold forward须另验 |
| Hepta cell/HIA | 本批Rust资格接口和独立CLI | 有有限数值原语可作验证参考 | Rust模块存在不证明HIA全部模型/F32梯度或远端作业正常；旧UNKNOWN不由本批改变 |

## 文本记忆产品链

`codex-rs/memories/write/src/start.rs`，Git `307684c7e6847a979cd24d730a54ac75e7a29520`，21–88行：
persistent root + feature → layout/prune/rate guard → phase1 → phase2。

`phase1.rs`，Git `272e9870e5f1d499df6b4f651939a09f09a537d1`，50–570行：
带ownership token的合格rollout → 原文本清理/schema → ModelClient响应 → Stage1Output成功/无输出/失败持久状态。

`runtime.rs`，Git `b5bcef3aa7a25607da4ad3f4e3762dd6c0aded8d`，113–330行：
真实stream_memory_with_policy和MemoryConsolidation ThreadManager启动/首turn。这些调用不应被贬成“只有类型”，也不能外推成数值训练。

`phase2.rs`，Git `b3c0fbb2450f75c792a73ec34a9e9c0fedabadd0`，47–556行：
global lease → raw/summary/diff → consolidation agent → heartbeat/终态观察/shutdown → artifact验证 → 再确认owner → baseline与水位。token费用、原sandbox/profile和内部来源都按原合同传递。本批不为训练目标放宽资格、租约或权限。

这条链可以管理合法文本经验；若作为训练样本，还需独立数据版本、使用资格、目标/损失、优化器和权重发布合同。当前文件/DB成功不自动授予训练资格，也不证明模型学到了这些文本。

## 有限数值资格链

`qualification/wsp_homogeneous_roundoff_20261201/src/lowering.rs`，Git `e1c1f05293502931baacb76dee1815219e91fdb5`，31–112行，实际消费hepta_homogeneous_belief_circuit_public::Program。保留节点/term顺序、拒绝非dyadic，对每个给定word计算完整编码差rho。

同目录 `circuit.rs`，Git `e0cbe59294907e80a7511b4a14abd08ea5067105`，188–323行，区分ideal与word，传播编码/舍入误差，实际差超界便拒绝。原模型若有FMA、不同累加顺序、tanh/softmax或矩阵核，不能省略为“等价代码”。

`machine.rs`，Git `b688b2450fe62f93c6fa793700049165b17fdad7`，125–235行，确有native浮点函数及返回word记录；circuit前后只读MXCSR。源码存在不等于本轮运行，点证书也不是全参数域实数证明。

`dag.rs`，Git `904531e01a503e8c2d2f7a7bb605fc75a7ab1b81`，186–199行，先把每个legal action ideal绑定成同DAG共同正scale·Qstar，才允许action/loss结论。值得继承的是这个强绑定要求：未关联的网络score不能放进guard就宣称模型已认证。

可借鉴的是provenance、运算顺序、有限域、失败前缀、“完整证书才admit”的工程合同。其线性Bellman界和自由动作oracle不能直接成为原NDU最优性结论。

## 策略类、风险和资源

精确policy guard的给定递推为 terminal+Σweight·(child−fee)，oracle逐节点自由选动作。若原多模态policy必须由同一共享头/θ产生，或输出竞争动态预算，节点动作通常不能独立选择。该oracle至多为给定外部类参考；缺少可表示性/预算约束证明时，不是原实现可部署portfolio。

coupled refinement只在共同物理reward/fee/transition坐标由调用者声明时有效。它保留费用耦合，提示成本应正确绑定；但真实encoder状态、输出修订、动态费用与非线性utility仍要独立建模。terminal permutation更窄，只给二分类terminal方向、原word置换和同law权重组合，不能解释成当前四输出质量增益。

最小代码级断点不是再添一个相近名称的guard，而是明确真实适配层：

1. 导入合法原encoder/bank状态，保留来源、mask、预算及history/belief；
2. 调用已存在四输出forward，保存实际action/chance/feedback/cost；
3. 把该物理过程交原递归NDU，而非线性替代目标；
4. 用真实梯度/参数更新接口训练，区分adapter和基础encoder；
5. 保存完整数值checkpoint并合法冷加载，再以实际consumer运行结果进入原质量/资源admission。

每一项需要同版本producer和consumer调用证据。这里是实现要求，未伪称新适配源码或训练已完成；有限node自由动作、F32 word验证、连续utility证明与真实硬codec质量也须分别记录。

## 普通工程边界

F58-01是frozen replay读取cap的设计，不能算模型适配完成。B57 memory_import局部发布责任在service394–432补证，service仅报告错误，没有补偿queue；应在发布owner处修复。

runtime显式submit错误有shutdown责任，但本批没有证明公开任意取消触发路径，不制造复现。sparse outward arithmetic的外层浮点环境合同待核，不猜历史错算或OOM。HIA/云端原UNKNOWN、ROOT实际候选/filter/质量结论由原执行证据决定，本批没有H/科学调用。

本批50文件428,072B/12,399L；正式ROOT2,793、候选并集2,893。下一批50路径沿文本记忆读取、rollout和真实MCP/线程生命周期继续查consumer。全仓与全模态训练目标均未声称完成。
