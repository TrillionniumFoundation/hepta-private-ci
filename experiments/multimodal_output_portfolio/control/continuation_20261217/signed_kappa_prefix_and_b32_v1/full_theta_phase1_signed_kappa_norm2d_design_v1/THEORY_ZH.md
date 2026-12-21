# 固定有理范数的二维整数归约：等价候选与证据边界

## 1. 原正常失败保留

原科学作业 1a2961a5430-d253-1580 正常发布 INCOMPLETE_FIXED_MENU、退出码 1、9 件原始文件共 405,901 B。RESULT 明确 proposal_completed=false，实际树进入/返回均为 0。因此没有新提案、参数端点、实际质量结论或共同可行点。

原运行保存 CPU 24.340082509000002 s、wall 240.49430156918243 s、RSS 408,948,736 B。原 240 s 工作 wall 门触发，180 s CPU 门未触发。栈位于 exact_square_sum 第 141 行的入口 check()，在该次调用的整数分解之前。PROGRESS_FINAL 保存 25 个完整 native 范数记录、下一行索引 25、26 次原始梯度读取声明及原 8 个功能案例。它没有逐阶段 CPU/wall 明细，不能据停止栈判定 scatter、读取、调度或其他环节是根因。

本修改是小范围数学等价候选，不保证运行时间改善或在原预算内完成，不改原失败记录，也不是重放授权。

原件身份：

| 原件 | Bytes | SHA256 |
|---|---:|---|
| 原核心 | 41,733 | bc65c67f68368a440798675d5e8281269acdb09bf27e6e71429379d497960a03 |
| PROGRESS_FINAL.json | 317,026 | fbb5acafa29c631c0223ea21b822a7544f028b742d5e03542bb652d3c74cea2b |
| RESULT.json | 2,290 | c2a09a65e44b89ab3b44c766f820d759e95441fb93cfc3dadaf59d53f0af90f4 |
| RUNTIME.json | 928 | 580b0dabcda3f28382a33f21ce4b0032be525fd0dc465a5dfafd64a5c4ae991c |
| 原终态完整响应 | 953 | 26c2eefa9904c001558187983bd5baf508d403ea6b9ed3b25031451b162427c4 |

## 2. 原有整数数学对象

输入为 CPU contiguous binary64 一维数组 x，1≤length(x)≤P=827123。每个非零字是正规数，无偏指数 E∈[-171,127]；正负零均先排除。写

\[
|x_j|=M_j2^{E_j-52},\qquad 2^{52}\le M_j<2^{53}.
\]

令 e_j=E_j+171∈{0,…,298}，按原 18/18/17 位拆分

\[
M_j=a_j+2^{18}b_j+2^{36}c_j,\quad
0\le a_j,b_j<2^{18},\quad 0\le c_j<2^{17}.
\]

五个非负整数系数为

\[
v_{0j}=a_j^2,\quad v_{1j}=2a_jb_j,\quad
v_{2j}=b_j^2+2a_jc_j,\quad
v_{3j}=2b_jc_j,\quad v_{4j}=c_j^2.
\]

于是 M_j²=Σ_r 2^{18r}v_{rj}。每项 v_{rj}<2^{37}；乘法与加法均在 signed int64 内精确。定义全部 1495 个桶

\[
B_{r,e}=\sum_{j:e_j=e}v_{rj}.
\]

任意一桶、任意非负部分和小于 P·2^{37}<2^{57}。因此重排加法没有溢出或舍入。原整数 Q 及平方和为

\[
Q=\sum_{r=0}^{4}\sum_{e=0}^{298}B_{r,e}2^{2e+18r},\qquad
\sum_jx_j^2=Q/2^{446}.
\]

分母 446 来自 2E−104=2(E+171)−446。原 Q<2^{722} 检查保持。非零集合为空时全部 1495 个桶为零；输入数组本身仍至少含一个词。

## 3. 两种 scatter 的逐桶等价命题

**命题。** 在第 2 节准入域与 CPU int64 操作语义下，两种实现产生相同的全部 B_{r,e}，继而产生相同 Q、精确平方和及原最小 dyadic σ。

旧实现对每 r 调用一次 B[r,:].scatter_add_(0,index,parts[r])。候选令 S=stack(parts)，shape=(5,N)，再将 index 扩为只读矩阵 I，I[r,j]=e_j，shape=(5,N)，执行 bins.scatter_add_(1,I,S)。

**证明。** dim=1 的源元素 S[r,j] 只加到 B[r,I[r,j]]=B[r,e_j]，不混合不同 r。因此每个 (r,e) 的加数多重集相同。非负部分和小于 2^57，使任意顺序都得到相同 int64 整数。N=0 时两者都不增加任何桶。其后 tolist、Python 整数位移、Q/2^446 及固定 292 个 dyadic 比较逐字未改，结论成立。□

这是函数成功完成时的数值等价性，不是资源轨迹或失败前缀等价性。新增临时存储及一次额外 deadline 检查可能改变停止时刻。新保存记录的 primitive 次数与元数据也应不同。

## 4. 官方 API 条件

依据 PyTorch 2.14 官方文档：

- [Tensor.scatter_add_](https://docs.pytorch.org/docs/2.14/generated/torch.Tensor.scatter_add_.html)：输入与 index/src 维数相同，dim 决定累加轴；候选让 index/src 完整 shape 相同，不依赖广播。空 index 保持输出不变。
- [Tensor.expand](https://docs.pytorch.org/docs/2.14/generated/torch.Tensor.expand.html)：expand 产生 stride-zero view。候选只读 expanded index，绝不原地写它；不以此声称后继 backend 没有临时分配。
- [torch.stack](https://docs.pytorch.org/docs/2.14/generated/torch.stack.html)：五个同 shape 向量沿新维组成 (5,N)。

候选显式核 source/index 的 CPU、int64 与相同 (5,N) shape；原指数、系数、桶上界均保留。没有浮点 scatter、近似 sqrt、未检查的窄整数或抽样替代。API 文档支持运算语义，不证明实际 backend 的性能或替代真实回执。

## 5. 确切源码改动范围

SOURCE_DELTA.patch 只有两个 hunk：

1. 先核五个系数向量，再 stack 和只读 expand，以一次 dim=1 scatter 累加全部桶；桶导出前仍逐 lane 验界。
2. integer_scatter_calls 从 5 改为 1，另记 integer_coefficient_lanes=5、expanded_index_is_read_only=true、additional_stack_int64_words=5N。

原指数剥离、18/18/17 位分解、1495 桶、Q、292 个尺度比较、零梯度约定、文本 mask、48 native VJP 来源、全 2304 收缩、195 行模型、16×16 有限算法、exact 两项模型门、三个 λ 与实际全部验收逐字未动。

signed_kappa_restoration_2d_candidate.py 位于独立静态设计目录；没有改旧 41,733 B 核心或其 INPUT。它不是旧 SHA 合同的原位替换，没有可执行的新科学 PROCESS。未来完整新身份须重新绑定源码、计数、运行位置与实际接收器。

## 6. 成本、固定菜单与不能承诺的事项

原固定菜单仍为 8 个功能案例共 13 个词，加 48 个完整 native 范数。每次仍有五条系数 lane 和 1495 个桶。若全部完成，scatter primitive 次数从 56×5=280 变为 56，语义归约加数没有减少；额外 deadline 检查最多 56 次。

stack 增加 5N 个 int64 的显式暂存，保守 N≤827123 时为 33,084,920 B。原五个 parts 同时存活，不能把新增暂存说成替代原内存。expand 本身是 view；backend 仍可能有其他内部暂存。删除 Python 引用不保证进程 RSS 立即下降。

渐近工作仍为 O(5N+1495)，并新增 stack 拷贝。较少 API 调用不自动意味着更快；2D 访问布局、拷贝或调度均可能抵销收益。没有基准测试、性能保证或旧耗时根因结论。

未来若 ROOT 批准一个新身份，仍保持原 180 CPU /240 工作 wall /250 发布 wall、1 GiB cgroup、swap 0、单 CPU、nice 15、原输入/输出上限与完整科学菜单。CPU 具体放置须由 ROOT 基于当时实际允许集合另行冻结；本稿不选 CPU，不更改亲和或资源配置。

## 7. 独立阶段观察的下一增量

建议新身份仅增只读过程时钟：每 norm、Gram、有限 solver、每实际 endpoint 的开始/正常结束/异常出口保存 process_time、monotonic 和 getrusage 原始累计值（minor/major faults、block IO、voluntary/involuntary context switches）。以原真实 start 为参照，记录阶段标签与完成计数；不凭观测跳过工作、切换算法、调整步长、选择端点或改 deadline。存储量与输出帽须事先固定。

阶段观察不在本稿两个 hunk 内，不能声称当前候选已经提供这些记录。它应作为单独完整源码差分审阅。旧没有记录的阶段时长不能倒填。未来新数据也只能解释该次观测，不能反推旧作业的唯一因果。

## 8. 闭合与未闭合

已闭合的是逐桶数学等价证明、固定 int64 无溢出界、源码两处文本差分与静态 API 条件。作者未执行源码、import、AST、模型、solver、native 或 H。

尚未闭合的是新 backend 的实际功能表现、时耗、峰值内存、完整新科学运行、提案/端点质量与共同可行性。原 48 VJP 身份依赖既有接收，不因此升级为其计算图导数正确性的独立证明。原失败保持不变。
