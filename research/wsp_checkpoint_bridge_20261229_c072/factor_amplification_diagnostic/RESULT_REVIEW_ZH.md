# 实际因子聚合：独立结果窄审

## 结论与范围

只读审查通过。读取原公开 RESULT、冻结协议、公开执行回执和根代理结果审查，使用整数有理数重新核对五组聚合恒等式及静态计数；没有重读私有因子，没有重新求矩阵乘积，没有导入或运行诊断源，没有新远端调用、模型前向、训练或编辑。

原 RESULT 为 6,229 字节，SHA `398a650653e2f46ece74b7ebab10903078eacd6734bdc636d8518a39a1c67ea6`；原协议 SHA `ce72bc0c6db77b92c621715aa2aa48ca7b8033fe3bf55f6fac26ef23e7f5dff5`；公开 EXECUTION 为 3,850 字节，SHA `3d8ee68ef2b7ada43225ca5de5649ee2b770f55a04106bf1a9665cde4fae1dd3`。实际 runner、helper、数学稿的当前 SHA 与协议及结果全部一致。

## 精确聚合核对

对每个已存在的因子对，按公开有理数检查

\[
R=\frac{\|A\|_F^2\|B\|_F^2}{\|BA\|_F^2}\ge 1.
\]

五条记录的三个范数平方均严格正，所报 R 与分式恒等式精确相等。以下数值是向下截取 18 位的小数展示，判定使用原有理数。

| Checkpoint | 层 | 因子宽度参数 | R |
| --- | --- | ---: | ---: |
| parent | scorer.1 | 2 | 1.949296986705940096 |
| parent | scorer.3 | 1 | 1，精确 |
| parent | act_head.2 | 缺失 | null，未虚构零因子 |
| child | scorer.1 | 2 | 1.498079403238238316 |
| child | scorer.3 | 1 | 1，精确 |
| child | act_head.2 | 1 | 1，精确 |

这六条记录包含五个实际因子对和单独的 parent ACT absent 项。三个非零宽度 1 因子对的 R 必然恰为 1；这项恒等式不证明嵌套 F32 执行或含 base 加法的数值安全。宽度 2 也不是实际矩阵秩的测量，本轮没有 SVD。

每组范数乘积不等式及 `positive_numerator_zero_denominator=false` 与公开整数一致，五组精确 BA 都非零。因此未观察到本定义中的“非零因子、精确 BA 为零”；没有设置病态或安全阈值，不能从有限比值推出错误根因，更不能推出一般的 native roundoff 上界。

## 数量、身份和原终态

逐条用 shape 核对并相加得到：4,692 个因子标量、7,808 个 BA 输出标量、13,952 次标量乘法，与 RESULT 和协议相等。输入四项 SHA 对上原 parent/child、child manifest 和 original job；结果报告原输入前后不变。这里描述的是各适配器相对 base 的实数 BA，不能代替 child−parent 改变量、完整有效权重或原预算中的 RNE 计费。

公开执行回执绑定原作业 `1a2c59b35fc-49c7-1df2c`，一次启动、durable succeeded、exit 0、stdout 209 字节、stderr 0，没有重试、取消或超时。该回执说明在工具会话恢复后只读收回原 request/start/exit/witness 等字节；本审查没有独立再次读取远端私有生命周期，保留这一证据来源边界，不把会话恢复误称重跑。

资源请求与冻结协议一致：512 MiB、1 CPU、nice 15、60 秒。原 RESULT 的 self-cgroup 是 536,870,912 字节、单 CPU 配额及单 CPU affinity；峰值 22,773,760 字节，OOM 计数为 0。原诊断 wall 约 0.00696 秒、CPU 约 0.00670 秒；这些是原小型精确聚合工作量，不是模型推理速度。

原结果的 base reads、模型前向、SVD、训练、重平衡、候选及编辑均为 0，且明确没有质量改善或数值安全结论。根代理的公开结果审查与本次独立重聚合结论一致。

## 新增审查材料

`INDEPENDENT_RATIONAL_READBACK.public.json` 为 4,325 字节，SHA `9576424861cf98fb6c82c99819f0a17c777d36455b9fa659564b97b84feb47f1`。它只保存对原公开聚合值的恒等式核对、shape 计数、证据绑定和资源摘要；新增科学执行次数为 0。原源、协议、RESULT 与 EXECUTION 字节均未修改。
