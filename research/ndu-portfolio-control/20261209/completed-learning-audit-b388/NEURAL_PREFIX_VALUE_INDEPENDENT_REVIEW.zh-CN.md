# 实际 Hepta prefix driver：值区间、绑定与时序独立审阅

只读范围是 `ndu-neural-prefix-b388` 的 `valuation.py`、`admission.py`、`PROTOCOL.json`，以及 `run.py` 的 spec/身份/目标读取/reader 调用；同时核读 unchanged parent 的 `LearningTargetTable.full_targets` 和 `kernel_intervals.pair_record`。另一独立审阅者负责 native state clone、原 path parity 和完整操作计数。此记录不替代后续真实资格，计 0 新神经路径和 0 新梯度。

## 数学接口

每个实际完成的 joint 输出 Y 使用 G(Y,T)=1+k_native_joint(Y,T)，外部完整条件 Q 由原 reader 返回。代码先逐目标计算 w/(1+k)，然后求和；没有把它改成 1/(1+E[k])。kernel 的区间 [l,u] 被变换为 [1/(1+u),1/(1+l)]，方向正确。权重是精确正 Fraction 且总质量为 1。

最终对 reciprocal 均值下界做 Q64 floor、上界做 Q64 ceil，均向外。理论端点 1/2 与 1 在此 dyadic 网格上精确可表示，因此下取整不会越过 1/2，上取整不会超过 1。parent kernel 本身校验整数平方距离无溢出、指数自变量范围和有理 Taylor/squaring 包围；本 driver 不把 libm 浮点值当作唯一风险依据。

三个固定输入各 alpha=1/60，整体 union error budget 为 1/20。reader 内部再把每树 alpha 在节点 union 和全树 bounded-differences+Jensen-bias 方法之间各分一半。三个共同固定 income=1/16、beta=1 与已审数学假设一致；正 income 是明示 qualification profile，不声称已经证明正确的计算激励。

## 身份与信息顺序

每棵树的 model、encoder、public input、target rule、preference、kernel source 和固定 schedule 七项身份在生成前建立，交给每个节点和 reader。target 绑定使用已核数据版本、mask、完整可见 public 值及固定条件律规则；parent full_targets 又逐项核对真实 group、完整支持、目标媒体和精确权重。

末层的一组独立基础创新包括第三次 core、确定 STOP/decoder 和完整 terminal emission；它符合 reader 中“最后一步包含 emission”的定义。目标直到全部 128 个 leaf 和原路径 parity 都完成之后才做 case 读取与评价。用于 unchanged parent 四交付 guard 的固定叶是 (0,0,0)、(1,0,0)、(2,0,0)、(3,0,0)，属于不同首层分支；没有把同一个 stochastic prefix 的四个叶冒充独立学生。其余 128 个相关叶也没有被当成 IID MMD 样本。

全数据 admission 会在生成前核对全部原字节，这与 case 目标不进入生成器的程序接口限制不同；protocol 已明确不宣称 OS 级数据不可访问。生成器和创新地址未从 Q 或已观察质量接收输入。

## 保留的限制

固定地址、唯一 seed 和一棵成功树不能证明独立理想创新、完整 clone 或全域 total bounded kernel。code 和 protocol 明示这些条件；任何数值拒绝保留 prefix 并终止，不补种子、不生成假叶、不把失败替成祖先。该 qualification 因而只是条件于所列假设的值区间与实际接口证据，不是一般浮点全域定理。

本次范围未见阻止封存后运行零训练资格的新增公式或值接口阻断。真实 387 交付、513 core、原媒体 parity、父子状态完整性及计数是否全部完成，仍需由实际运行与独立原件检查确认。
