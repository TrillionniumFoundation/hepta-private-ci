# Selected-risk 独立静态审阅

日期：2026-12-21。范围：指定六个源码/测试文件，并只读追踪 torch_objective.py 与 selected_train.py 的调用合同。
本地没有 Torch；本次没有执行任何 Torch 测试、远程任务、训练或 GitHub 推送。
仅新增本文件和 test_selected_risk_adversarial.py；下列“预计失败”不是实际运行结果。
本地仅完成 AST 语法解析和行数检查；新增测试 143 行、6 个 test 方法，不等于测试通过。

## 结论与优先级

当前“每臂独立模型、串行调用、joint 全参数可训练、固定 float64 CPU、正常概率范围”路径未静态发现无条件阻断性算法错误。
但有三组真实边界缺陷，不能把现有正常输入测试扩展成通用安全或并发等价保证。

| 项 | 静态发现 | 对当前实验的影响 |
| --- | --- | --- |
| R1 / P1 范围门禁 | complete_zero_gradients 不检查 requires_grad，给冻结参数创建 grad=0 | 当前 joint 不触发；冻结/切臂复用时，已有 Adam 动量会继续更新冻结参数 |
| R2 / P1 比较资格 | selected 拒绝合法动作概率下溢，dense 无同等检查 | 极端但有限 logits 下两臂不再具有相同准入域；不可静默把下溢当结构零 |
| R3 / P2 并发与恢复 | dense_batch 临时覆写实例 model.linear；恢复会留下实例属性，同实例交错调用还可泄漏包装器 | 当前串行独立模型不构成数值阻断；共享实例并发与精确状态恢复不成立 |

## 1. 逐步 RNG 与 route→leaf

静态追踪顺序一致：初始 token → 全批首个 actor → 首步 T 子批 token → 未停止子批第二 actor → IT 子批 token。
selected 的 nonzero 索引和 dense 的布尔索引均保留原行顺序；图像更新本身不消费 RNG。
STOP 全批时两者都应在前两次 categorical 后结束，不能为不存在的后继额外抽样。
五路偏移为 0/10/110/210/220；T、TI、IT 使用 initial*10+terminal_token，STOP/I 使用 initial。
原测试已经穷举 320 forced 叶；新增 scripted test 只针对实际调用次序、混合子批和空 continuation，不重复实现采样器。
新增脚本强制混合路径的预期叶为 [1,36,147,214,278]，对应五种 route。
脚本替换 multinomial，因此不证明真实 RNG 耦合；原 test_sequential_draws_and_rng_are_strongly_coupled 仍须实际运行。
model.py 使用 softmax，selected 使用 exp(log_softmax)，且 dense/selected 的矩阵批形状不同：数学同律不保证逐位概率相同。
因此相同 seed 不构成所有浮点状态下样本必同的定理；应保留逐步 leaf/RNG 对照，分歧时不可继续称为强配对。

## 2. LOO 与 detach

selected_risk.py:49 的 reward.detach 与 critic.detach 已同时切断 weight、coefficient 和 LOO baseline 的参数链。
model_loss 保留 reward 和 log_probability 的直接梯度；critic_loss 只保留 critic 链，固定独立 critic 合同下符号正确。
K=1 使用零 baseline；K>1 为同输入其他 iid 抽样均值。静态未发现自身样本混入或跨输入归约。
新增测试直接检查 reward/logp 两个偏导、模型→critic 的断链、critic→模型的断链及 K=1/K=3。
该合同不覆盖共享 live critic encoder、同批更新后再回填 critic、相关 family 样本或二阶 Hessian。

## 3. Adam None/零的缺陷边界

selected_risk.py:64–71 无条件遍历传入参数并将 None 改为零，包括 requires_grad=False。
Adam 跳过 None；非 None 的零梯度仍推进 step 并衰减/使用历史动量。因此冻结前已有非零动量时，补零后仍会移动参数。
新增最小反例先完成一次非零 Adam 更新，再清梯度并冻结，调用补零和 step，要求权重、时钟、None 状态不变。
按当前源码该回归预计失败；没有在本地执行。不能把“从来没有动量且无 decay 时暂时不动”视为正确冻结语义。
selected_train.py:22 固定 joint，当前组中的参数均可训练；本项不是指控当前已发生冻结参数污染。
建议主代理限定 helper 的可训练参数合同，或明确跳过冻结参数，并另行决定冻结前残留梯度的清理责任。

## 4. 合法概率下溢的比较缺口

path_math.py:29–41 对合法概率要求严格正；model.py:117–125 的 dense action_probabilities 没有同等检查。
令 actor alpha=0、beta=[0,0,-1000]：合法 IMAGE 分支 softmax 下溢为零。
selected 在首 actor distribution 拒绝；dense 的 multinomial 只在剩余正分支抽样，log_mass 对零项做屏蔽，所选结果仍可有限。
新增测试要求两臂均以概率/下溢错误拒绝；dense 分支按当前源码预计失败，待 ROG 实际复核。
这不是建议加 floor；floor 改变 law。应明确统一准入域，并将合法下溢与结构性 mask 区分。

## 5. model.linear 装饰的确定性状态问题

dense_risk.py:48/58/62 保存 bound method、写入包装函数，再赋回 bound method。
初始 linear 通常来自类描述符，实例原本没有该键；成功或异常恢复后新增实例 linear 属性，未精确恢复原查找状态。
新增失败路径测试检查调用行为恢复和实例键集合恢复；前者应成立，后者按当前源码预计失败。
同一实例交错时：A 保存原方法并装 A；B 保存 A 并装 B；A 先恢复原方法；B 最后恢复 A，导致 A 包装器遗留。
新增双线程 Event 测试固定这个顺序，只注入 tree 失败，不运行模型前向；预计暴露 stale wrapper。
这不是普通 LIFO 嵌套的反例，也不说明独立实例/独立进程会串扰。
建议采用非实例全局的计数方式，或明确禁止并锁定同实例重叠调用；仅加 try/finally 不能解决非 LIFO 交错。
selected_train.update 也临时覆写 tree；本轮没有修改或额外测试该新主体，主代理应沿相同恢复原则检查。

## 6. 新增测试与执行要求

test_selected_risk_adversarial.py 共 6 个测试：两个语义回归和四个预计暴露现有边界缺陷的回归。
不使用 expectedFailure/skip 隐藏问题；不安装 Torch，不改模型、不改原测试或打包脚本。
复用 test_selected_risk 的现有输入 fixture；打包时须同时带它以及其依赖、generator.npz、actor.npz、data.npz 和冻结 model.py。
在主代理管理的冻结执行目录运行：python -B -m unittest -v test_selected_risk_adversarial。
既有 8 个测试和新测试均须报告原始通过/失败及修复前后源码身份；本次不提供通过数量。
只允许主代理按原范围修主体和安排远程执行；本审阅不作性能、训练完成或全域等价声明。

## 固定审阅身份（SHA-256）

- selected_risk.py：5bf32068acd2913578c8792af43e370b1bc370f7ac0036cb27535b2d0fd31beb
- dense_risk.py：a22118a7bbfe97cd977fd8340caa04cc1015816a1291e84650920a8f9b1a6e5c
- test_selected_risk.py 最终复核：0260683c5d4eb8d043ef1ead41dfc01ac7012d7104baf0c3bf442c4da9cc880a
- selected_paths.py：5a8e7c2e63401e80e321745d64a4cfa6788b26504730905b5ffb29836c87b115
- path_math.py：20cb52cf059b6555c44900f3da5c8dd84cc2ca702c7d224bcfa4f5b2d57f91ce
- frozen_inputs/model.py：a03e34fd752d09268cf530a80f60b82b0b8708f0c124023fa389468254cd8891

原测试初读 SHA 为 06db6af9c8634125e365741661d452bae1a439a8346c5502ea63c6563135f4eb；复核观察到其他写入者仅给 assert_tensor_close 的诊断表达式添加 detach，本审阅未改该文件，已核对更新内容。其余五个指定源码身份未变。
