# 独立复核：隐式双价值控制与直接编译

日期：2026-12-08。本报告复核本轮新实现，不混用原仓已有结果；有限数值检查仅用于排错，不能替代下述全域推导。

## 结论

`math_work/implicit_dual` 的全域局部唯一性、隐式梯度与 normalized Call/event 导数界推导成立。`weight_work/closed_loop_compiler.py` 的目标控制线性化与32个active-face枚举，在声明的有限状态模型和已知完整目标law/control条件下，构成有效的闭环控制器编译方法。它改变隐藏动力学反馈参数，不只是拟合输出readout。

它尚未推导任意未来变化策略的全局Bellman值，也没有解决从raw task自动获得完整目标控制的问题。局部固定点收缩不意味着循环状态轨迹无限时间收缩。不能据这两项组件成功直接宣称全网免BP训练、全模态优势或生产模型已经替换。

## 数学复核

1. Bernoulli rates 导数满足 `B'(p)+B'(-p)=-1`，因此内部节点有 `|up_u|+|down_u|=β/h`；反射端删去up项不会增大界。补齐吸收状态后，保守generator的行绝对导数和不超过 `2β/h`。
2. 完整一步resolvent `T=(I−dt Qtilde)^−1` 是行随机矩阵，`T_u=dt T Qtilde_u T`，由此获得实际reset/age一步矩阵的统一界 `||P_u||∞≤K=2dtβ/h`。
3. 当前冻结控制的两条值满足 `C=(I−zP)^−1 bC`、`J=(I−zP)^−1 bJ`，其中 `bC=dt*g`，`bJ=z*event`。normalized fields 在 `[0,1]`，导数界分别为 `Hc=zK/(1−z)`、`Hj=K/(1−z)`。事件reward随control变化，`J_u`必须包括这一项；现实现有包括。
4. 对固定完整概率law，`|wC|Hc+|wJ|Hj≤κ<1` 给出整个控制区间上的收缩，隐式分母 `1−s*(w·rho V_u)≥1−κ`。`controller.py` L114–152 的drive/gains/law及observable导数包含该分母，符号与维度正确。
5. 编译行 `[1,x,rho Cbar(u*),rho Jbar(u*)]` 配目标 `Uatanh(u*/U)`。行精确满足且law初值相同，局部唯一性与真实`rho P(u)`演化可逐时刻归纳出闭环轨迹相同。
6. 对近似行，因两law等质量且fields在`[0,1]`，有 `|(rho−rho*)f|≤osc(f)||rho−rho*||1/2`。于是 `δu≤G e/[2(1−κ)]+epsilon/(1−κ)`，`e_next≤e+K δu`。这是有限时域误差递推；其倍数可以大于一。外部输入不同或跨cell boundary闭环还需增加对应误差项。

上述归一化不是对原He–Xiong吸收违约价格原封不动的复用，而是同一神经reset生成模型的再生价值定义。`J`是重复事件的折现期望数，不能命名成单次default probability。

## 发现并修正的交接缺陷

原compiler容许 `actual_kappa≤requested_kappa+tolerance`，但runtime正确地严格拒绝超预算。一个active-face实例输出 `.7900000000000005`，会在同预算`.79`的runtime被拒绝。已通知作者，现版重新求解明确的内域 `max(0,κ−64 eps max(1,κ))`，不clip参数，最终严格检查实际bound不超过请求预算。返回metadata同时暴露两个预算。

独立重新运行该实例：请求`.79`、内域`.7899999999999858`，actual `.789999999999986`，同预算runtime接受，固定点残差 `4.44e−16`。inner约束和equalities仍采用浮点容差；数学最小范数定理不可表述成经过向外舍入认证的浮点全局最优。

## 本复核独立执行的数值检查

脚本 `review_implicit_compiler.py` 使用独立的通用SLSQP凸约束求解器，比较24个随机问题，维度4–8、不同行秩及不同正导数权重。参考求解从预先构造的可行witness开始，不用compiler答案初始化。加权L1域由四条全局线性不等式表示，与producer按四象限枚举的实现不同。

| 检查 | 本次结果 |
|---|---:|
| 随机凸投影问题 | 24 |
| 两种求解器参数最大差 | 8.8832e−14 |
| 最小改变量范数最大差 | 9.6811e−14 |
| 重复约束行前后参数最大差 | 1.3323e−15 |
| 同预算runtime交接 | 通过 |
| 不一致目标行 | 拒绝 |
| 不可行gain目标 | 拒绝 |

原始逐例数据和源码hash在 `IMPLICIT_COMPILER_REVIEW.json`。这组小型资格检验不是学习性能或训练速度测量；没有覆盖或重写producer的结果文件。

## 条件拟合速度对照审查

`compare_conditional_fitting.py` 的三方法同用54个完整law/input/control目标、同初始5参数、同gain域与trust域；target价格获取成本对每方法都计费。两个梯度参考都得到同一解析target design和SVD预条件，避免把解析结构信息只给compiler。共同验收为实际控制最大误差≤`1e−6`。

作者本轮最终冻结记录：直接编译总约`.46470s`，同解析design上的SLSQP约`.46912s`（2迭代），完整implicit-control-MSE梯度约`10.38257s`（37迭代，1242次root、8531次price）。以上总时包含target字段取得、拟合、共同验收，教师目标生成另报约`.46258s`。这些是作者执行的单次小CPU记录，本复核只审源代码与账目，没有将其当成自己的独立性能实验。

隐式梯度的 `optimizer_success=False` 源于callback在预定error gate达成后主动终止，单列 `gate_met=True` 合理；不能把它误报为优化失败后用失败时间算加速。反过来，同解析design的梯度方法几乎同速，说明主要节省来自解析消除非线性求值，不支持“直接写权重天然胜过所有梯度方法”。

共同最终root check调用同一个`ctl.solve`，并不是独立实现的oracle；另一项`validate_closed_loop_compiler.py`确实使用独立dense transition/value/root做自主重演，两种验证应明确区分。

## 下一步剩余条件

- 全网络接入需将law隐式导数组合到原生state adjoint，并计入每cell、每步的root与价值求解成本。
- 本轮classifier仍为显式lagged-price控制器，不能将其任务accuracy归给这个新同一控制隐式模块。
- 目标控制如何由真实任务获得、跨任务保留和不改变整体目标的严格native handoff，尚需独立资格验证。
- 原BP candidate合同应保持语义完整；解析edit必须使用自身有来源与成本证据的契约。
