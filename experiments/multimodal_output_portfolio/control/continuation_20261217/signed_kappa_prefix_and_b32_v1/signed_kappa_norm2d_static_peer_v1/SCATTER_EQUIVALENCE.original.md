# 五次整数分桶合并为一次 scatter：静态等价证明

## 结论

在原 CPU int64、维度、指数域与无溢出前提不变时，可以将 exact_square_sum 内五个一维 scatter 合并为一个二维 scatter。每个1495 bin 的整数结果完全相同，2^-446 网格分子、exact norm 和由它选择的 dyadic σ 不变。此结论不证明本次 wall 耗尽由 scatter 引起，也不承诺优化后在原预算内完成。

原科学 core 为 Git ddfb0cf722002fa83daed9919f73ea9103d30760，SHA256 bc65c67f68368a440798675d5e8281269acdb09bf27e6e71429379d497960a03。这里只复核提出的 primitive 替换，尚未取得、编译或执行新实现。

## 1. 明确数组与 API 条件

令 N 为去掉正负零后的词数，0≤N≤827123。原 index 是 N 个 int64，范围0..298；五个 part_r 都是 N 个非负 int64。目标 bins 是独立创建的全零 (5,299) int64 CPU 张量。

候选只作如下表达式替换，其他五个 part 的算式与检验保留：

```python
source = torch.stack(parts, dim=0)                 # (5, N)
indices = index.unsqueeze(0).expand(5, -1)        # (5, N), read only
bins.scatter_add_(1, indices, source)              # destination is bins
```

src/index/self 都为二维；index 与 src 同形，非分桶维均为5，index 的每项合法。scatter 不负责广播，必须显式 expand。扩展 index 只是只读视图；绝不能把它作为写入对象或原地改变其条目。bins 与 src/index 存储不能相互 alias。

官方 PyTorch 2.14 文档规定 scatter_add_ 按指定维的 index 加入目标、其他维保留源坐标，并明确空 index 返回原目标。expand 用零 stride 共享原数据，原地写入有别名限制。stack 要求输入等形并新增维度。这里分别直接按上述合同使用，未假设 CUDA 路径或自动广播。

- [scatter_add_ 2.14](https://docs.pytorch.org/docs/2.14/generated/torch.Tensor.scatter_add_.html)
- [expand 2.14](https://docs.pytorch.org/docs/2.14/generated/torch.Tensor.expand.html)
- [stack 2.14](https://docs.pytorch.org/docs/2.14/generated/torch.stack.html)

查询 stable 文档最先重定向至2.16；实际论证已改读明确2.14页面的API正文，不把新版本页当作原runtime执行证据。

## 2. 逐 lane 等价与无溢出

记 m_j 为 index[j]，s_{rj}=part_r[j]。原五次调用得到：

B_{r,e}=Σ_{j:m_j=e} s_{rj}。

二维调用中 indices[r,j]=m_j，dim=1 只替换第二坐标，第一坐标仍为r，因而每一项仍被加入 B_{r,m_j}。没有跨lane混合，没有遗漏或重复。N=0 时两方案都保留完整1495个零bin。

原 mantissa 分解 M=a+2^18 b+2^36 c，0≤a,b<2^18、0≤c<2^17。五项依次为 a²、2ab、b²+2ac、2bc、c²，每项都非负且严格小于2^37。任何 bin 至多累加 N<2^20 项，故它的最终值以及任意顺序下的非负部分和均小于2^57。各项乘法/加法及聚合均落在 signed int64 范围内，因此重新组织调用不会引入溢出、浮点舍入或顺序差异。

仍按同一顺序导出五行299整数，并计算 Q=Σ B_{r,e}·2^(2e+18r)。由 v=M·2^(E−52)、e=E+171，可得 Σv²=Q/2^446。原 E∈[-171,127]、Q<2^722 等检查保持；所有数值证明与旧方案相同。

## 3. 下游含义与边界

相同输入、相同parts、原完整检查都成立且两方案均执行完成时，bins/Q 完全相同。因此原292项精确 σ 扫描、最小性结果不变。如果其余代码逐字不变，这一 primitive 替换不改变其接收到的 scale；它本身没有增加基底方向、改变文本mask、替代GᵀB、增加候选或放宽原96 κ/filter。

不从这个局部等价直接声称全producer bitwise输出或科学成功：新版本仍需完整source delta、实际同一输入/runtime、原有正常功能fixture与实际验收。先前失败没有完整proposal，不能编造一份“原完成输出”作比较。不同的时间检查位置可能产生不同失败前缀，历史状态必须分别保存。

## 4. 资源与工作计数

只减少primitive调用次数：每次norm由5变1；若完整执行原48 native norm 加8个固定fixture，共56次norm，对应scatter调用总数280变56。1495整数bin、292σ候选、48方向、2304 Gram条目、原3 λ和全部科学门不减少。报告字段 integer_scatter_calls 必须如实更新，不能沿用旧值5。

stack 的显式额外暂存最多 5×827123×8=33084920 B；原五个parts同时存活时，这份复制会叠加，不能说“零额外内存”。expand 本身是视图，但后端可能仍有实现暂存，不能把公开API合同当作完整RSS保证。新版本继续受原1GiB、零swap和所有CPU/wall/service约束，不提高预算。

应保留所有dtype/shape/指数/part/bin上界、完整零输入处理及原功能菜单，在分配/聚合前后检查原deadline。减少调用次数不等于减少端到端耗时；本次CPU约24.34 s、wall约240.49 s仅能说明实际时间记录，缺少阶段计时，不能锁定瓶颈。

## 5. 未执行事项

这是纸面数学与官方API审阅，没有运行Torch、norm、fixture、solver、模型、receiver或项目测试，没有H/云/ref变化。只有ROOT审核完整新源码/合同后才能启动新的独立任务；旧未知/失败历史和原科学门保持。
