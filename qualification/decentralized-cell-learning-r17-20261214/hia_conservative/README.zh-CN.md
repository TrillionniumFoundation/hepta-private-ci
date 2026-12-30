# 比较型保守两范数门：数学与开发覆盖

本候选是原精确阈值核的独立、更加保守的充分条件。仅使用常量、无符号比较和AND，
可表达成六个常量、八个比较和七个AND：21ops、一个基本块、六u64输入、一个bool
输出，无乘除、移位、循环、内存或算术trap。它针对当前SafeCore操作和规模上限，
不修改后端guard。原精确核及其unsupported证据仍须保留。

## 谓词与证明

六输入为 `m,h,ua_hi,ua_lo,ub_hi,ub_lo`，其中
`Ua=2^64 ua_hi+ua_lo`，`Ub=2^64 ub_hi+ub_lo`。返回true恰好要求：

\[
2^{16}\le m\le2^{28},\quad1\le h\le128,\quad
u_{a,hi}=u_{b,hi}=0,\quad u_{a,lo},u_{b,lo}\le2^{31}-1.
\]

其余正确编码的u64输入返回false。任意接受输入都有

\[
2h(U_a+U_b)\le256(2^{32}-2)=2^{40}-512
<2^{40}\le256m^2.
\]

因此它蕴含原严格两范数不等式；边界余量512保证严格性。这些乘积只在数学证明中
出现，实际比较核不计算它们。新门并不完整：`m=1,h=1,Ua=Ub=0` 以及
`m=2^16,h=1,Ua=2^31,Ub=0` 都可被原门接受，却被新门拒绝。

对于准确的G/T/Q、λ=16、D=2^24，令R=DT−GQ、Uⱼ=||Rⱼ||²、h=||x||²。
G≽λI给出 `|xᵀG⁻¹(R_a−R_b)|≤sqrt(2h(Ua+Ub))/λ`。若m是正的候选减竞争者
Q24 logit差，新门使扰动界严格小于m，从而保留准确ridge分数的正差。旧残差采用
相反号时范数不变。必须对所有竞争者通过，不能只选择有利者；gap不可取绝对值。
zero-gap、zero-query、zero-RHS需要独立调用方规则。

六个数字仍须绑定同一真实G/T/Q、特征/动作顺序、λ、比例及snapshot。本门不证明
远端cell诚实，不认证owner当前性，也不授予更新或奖励权限。实际Core-to-machine
证明仍依赖真实checker及精确artifact回执，不由上述源级推导替代。

## 完整保留面板的结果

[PROTOCOL.md](PROTOCOL.md)在本轮覆盖计算前冻结，SHA-256为
`03cfde20ffd796ed38c32761ea70553839bc68f4974f7595df998ad42ae487df`。
[coverage.py](coverage.py)对原256个历史开发查询的全部26个竞争动作执行检查，
逐一验证输入字节、h、logit范围、first-argmax及固定来源SHA。同时比较新谓词、
原精确u64门和直接的Python大整数不等式，没有新模型、任务采样或native运行。

|范围|原门接受|新门接受|损失|
|---|---:|---:|---:|
|候选/竞争者对|6656/6656|6656/6656|0|
|全部竞争者均通过的查询|256/256|256/256|0|

原输入与原exact决策序列SHA重新计算为
`20c90b8fc4e1d39fc1a1dce358b49c399af9e85653d35055beaee5673248dbba`，与旧结果完全
一致。另有13个具名边界检查，明确包括原门接受而新门拒绝的例子，全部通过。
历史面板零损失不等于两个门全域等价，也不是新的独立泛化或用户效果证据。

[coverage_results/coverage.json](coverage_results/coverage.json)保存全部查询结果、
边界案例与来源绑定。[coverage_results/pairs.jsonl.gz](coverage_results/pairs.jsonl.gz)
保留所有6656行的六输入、双方决策和完整拒绝原因。压缩65,532字节，解压1,210,351
字节，两种SHA均记录；没有筛掉失败项。本地整数覆盖耗时约0.089秒，不能视为机器
内核延迟、训练加速或网络性能测量。

```bash
python3 -B coverage.py \
  --norms ../r17_norm_bridge/results/results.json \
  --handoff ../r17_fast/native_handoff.json \
  --exact-gate ../r17_hia_gate/gate.py \
  --output reproduced_coverage
```

输出目录create-only；检查用显式异常，不依赖可被 `-O` 删除的assert。数学/覆盖
文件由 `MATH_MANIFEST.json` 单独冻结。fast agent另提供Core构造、admission、实际
机器核验和有限native运行的真实证据；最终结论应引用它们的实际status，不能预填
proved，更不能用第二候选追溯性地关闭原算术候选的unsupported结果。
