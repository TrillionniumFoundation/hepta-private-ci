# 主线新增实现交叉复算

[新增清单](../main_39.json) 从 63013c416ce53a464de2d071e6891b1d03b87e1d 到 7a242b9fdd3ae9b951d96ab7c6a69ffdb7aa9cea 有 36 个净变化对象，均已核对内容与摘要。主线另有 [36,066 个 blob 的路径清册](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7a242b9fdd3ae9b951d96ab7c6a69ffdb7aa9cea/research/hcsn_free_boundary_audit_20261230/PATH_COVERAGE_R2_ZH.md)，其快照为上一提交，不能将路径计数当作运行证据。

新发现的主线 [不应期模型](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/7a242b9fdd3ae9b951d96ab7c6a69ffdb7aa9cea/tools/hcsn/first_passage_refractory_20261230_r2) 和本分支 [双窗写入](RESET_ZH.md) 的期望电流推导重叠，不重复计为两种架构或独立创新。两者沿用同一单次首达原语。主线最小初始距离 0.25，最小重置距离 0.5，不应期 0.1 到 0.5。本分支两距离下限 0.75，不应期 0.125 到 1。主线的 13 个资格样本不并入本次计数。新贡献主要是将两个观测分离、实际反求 F32 参数和验证可达性。

[复核程序](reset_cross.py) 用本分支九个正向点及六组实际重读后的两个时间点，共 21 个输入。共同范围 18 个输入 × 14 个输出逐位一致。三个不应期大于 0.5 的输入按主线定义拒绝。[结果](reset_cross.json) 为 CPU 实跑。共享原语使其只适合检验两种求和、项数选择和导数接线的一致性，原始浮点核另有 erfc 和卷积数值复核。

重放时先准备 [原有依赖](RESET_ZH.md)，再将主线同一提交 tools/hcsn 下 first_passage_refractory_20261230_r2/model.py 和 first_passage_reset_20261230_r2/model.py 放进 fresh 下的同名目录，保持相对路径与原始字节。运行以下 Python。

~~~python
from pathlib import Path
from reset_cross import run
run(Path("fresh"),Path("reset_check.json"))
~~~

另有 [25 维实验预案](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/7a242b9fdd3ae9b951d96ab7c6a69ffdb7aa9cea/tools/hcsn/task_margin_edit_20261230_r3)。本分支 [同题比较](../direct24/belief/BELIEF_ZH.md) 的 B 行同样锁定原题、先验和测度。两假设归一化和双条件门另增加了信息。主线新增 [联合读出对偶](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/7a242b9fdd3ae9b951d96ab7c6a69ffdb7aa9cea/tools/parameter_field) 适用二次代价和输出间耦合约束。本分支的加权 L1 预算证书及真实存储检查不可由其数值收敛代替。
