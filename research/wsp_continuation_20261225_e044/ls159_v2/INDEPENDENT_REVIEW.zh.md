# LS159 v2 调用影子价实验独立静审

日期：2026-12-25。审查文件：`ls159_v2/price_teacher.py`、`run.py`、`cloud_entry.py`、`qualify.py` 及资格结果。未改这些文件，未执行拟合或查看新测试结果。

## 数学合同

固定 eta、环境费用和终端 decoder。把 teacher 的每次 inclusive 调用成本设为 $c'=1/100+\lambda$，其中 $\lambda\ge0$，terminal 调用也收费。令 $U_0(s)$ 为当前累计费用下 STOP 的风险调整效用，$A(s)>0$ 为原风险尺度。则

$$Q_\lambda(s,STOP)=U_0(s)-c',\qquad
Q_\lambda(s,a)=E[V_\lambda(s')]-c'$$

对 continuation 动作成立。因此相对 STOP 的标准化目标仍为

$$y_\lambda(s,a)=\frac{E[V_\lambda(s')]-U_0(s)}{A(s)}.$$

当前调用价抵消，不意味着未来调用惩罚消失；未来成本保留在 $V_\lambda(s')$ 中。三个终端动作共用当前成本，所以原终端 decoder 不需要更改。

对 teacher 产生的完整 PMF，逐 world 精确验收式为

$$V_\lambda(s_0)=S_\eta(\pi_\lambda)-\lambda E[C(\pi_\lambda)],$$

其中 $S_\eta$ 使用原来的 $1/100$ 调用费。最终 selection 和 test 始终使用原始 J；影子价不是额外实际收费，也不能加回候选收益来虚增质量。源码中的 `verified_teacher` 与评估路径符合这个合同。

若 $\lambda_2>\lambda_1$，在同一有限策略类上两个 teacher 都精确最优，则

$$S(\pi_1)-\lambda_1C(\pi_1)\ge S(\pi_2)-\lambda_1C(\pi_2),$$
$$S(\pi_2)-\lambda_2C(\pi_2)\ge S(\pi_1)-\lambda_2C(\pi_1).$$

相加推出 $C(\pi_2)\le C(\pi_1)$。这支持源码中 teacher calls 随 lambda 非增的断言。**这不保证拟合后的共享线性头 calls 也单调**，因为近似和 argmax 会改变策略。

## 求解与比较范围

特征、合法状态集合、样本权重和信任球不依赖 lambda，所以 Gram 与精确 LDL 可以共用。RHS 与目标常数必须按 lambda 单独编译，源码如此实现。每个 lambda 下 direct 与 Adam 使用同一 Gram/RHS/常数/球；两个方法各有 lambda=0 的对照选择和全菜单选择。

菜单 `{0,1/64,1/16,1/4}` 是预先固定的有限候选族。它不是最优对偶乘子的求解，也不保证最终读出满足硬 calls、均值或风险门。代码仍逐候选执行原 E6 的三个选择门，并在失败时回退 E6。

## 数据与云执行路径

- 训练模型剥离 nominal raw law；fit 输入不含独立评估 law。
- train/selection 使用新随机性和 learned law。test 随机性只在校验候选 seal 之后创建。
- 原八个 raw 读出臂全部保留；all-price 和 no-price 两种选择结果各自绑定参数身份。缺失 raw 或选中参数会失败，不会静默替换成零权重。
- wrapper 在导入 `run`/NumPy 前设置四类 BLAS/OpenMP 线程环境为 1。运行时校验环境；若 threadpoolctl 可用，再检查实际 pools 为单线程。phase 2 要求与 fit 的运行环境记录一致。
- source archive 按 protocol 的文件摘要逐个验收；fit/test 输出按封存身份传递。运行 CPU 上限是独立执行约束，超时不能当成完成的科学结果。

## 已有资格算例

两步 fixture 中，先 READ 再提交的价格目标是 $3/100-2\lambda$，立即 STOP 是 $-1/100-\lambda$；切换点为 $\lambda=1/25$。因此四个固定价对应 calls 为 `2,2,1,1`，root 为 `3/100,-1/800,-29/400,-13/50`。源码和资格 JSON 均一致。此算例没有 checkpoint、encoder forward 或随机 world，不能替代云上的正式模型质量评估。

审计结论：未发现阻断 freeze 的数学或信息流错误。后续仍须完整报告新数据上的实际选择、三个预算门、独立 law 质量和方法成本，不能从 teacher 单调性推断参数编辑已解决端到端收益问题。
