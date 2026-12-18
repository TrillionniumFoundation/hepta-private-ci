# Joint v5：同一缓存中的两层 count 尾质量

状态：源码候选与静态推导；未 import、未 AST、未解 LP、未计算新 exp/CDF、未运行 gate。
固定 λ=500 的同一 85 参数候选、理想 law、16 prompts、9 gap bins、count 0…7；不改训练/数据/误差预算。

## 1. 实际起点与证据范围

本次实读取并核身份的是 commit `2696b94c0c52c04f2818f27d04f9a6cf2fd08d05` 的全部 61 文件（1,332,316 B）。
其中 52 文件与原 artifact manifest 配对，全部吻合；其余 9 件是 README/H 外层记录/最终 manifest 或 receipt。
另实取并按 index 核了全部 16 原 coarse prompt；不是只看摘要，也没有重新运行原求值。

原 v4 result `aaadc264ff29db3c7cdcaa5dd7656433e76dde7c` 明确：
- finite-λ normalized partition ratio：[0.98473397862849824035, 1.00165019932378032850]；
- CE gain：[-0.00235548462991785355, 0.02197678106365656085]；
- verdict=inconclusive，accepted=false；448 LP、0 新 CDF，16 prompts 完整；
- 全局 domain 项只加一次，约 1.0800005e−8；finite-λ 转移约 2.5e−16。

上述原结论不被候选代码覆盖。本页不证明真实增益为正，也不证明它为负。

## 2. 原区间宽度的定位

这里只对已保存 decimal endpoint 字做精确整数加减乘；展示小数经普通显示舍入，非新 acceptance 计算。
令原初始 bin 质量为 \([l_{\rho j},u_{\rho j}]\)，原联合 child 界为 \([L_{\rho j},U_{\rho j}]\)。
诊断项为
\[
 C_j={1\over16}\sum_{x,\rho}l_{\rho j}(U_{\rho j}-L_{\rho j}),\qquad
 E={1\over16}\sum_{x,\rho}(u_{\rho j}-l_{\rho j})U_{\rho j}.
\]
它们定位矩形包络宽度，不是所有约束的唯一、相互独立的因果分解。

| target | 四 prompt 平均下界 | 平均上界 | 平均宽度 |
|---|---:|---:|---:|
| TEXT | .9724664367151434 | 1.0004304828434136 | .02796404612827014 |
| AUDIO | .9867889284549334 | .9997478925924784 | .01295896413754503 |
| IMAGE | .9862497621371642 | .9993579174093611 | .01310815527219686 |
| VIDEO | .9934307872067530 | 1.0070644612498483 | .01363367404309516 |

\(C_0,C_1,C_2\) 分别约 .00635194532、.00833047467、.00205787769，占 \(\sum C_j\) 的 98.9601%。
\(E\) 约 5.6491e−23。故提高 CDF 浮点精度或仅压缩初始质量区间，不会处理当前主要差距。
主障碍是前三个粗 gap bin 内 continuation 的变化，以及由同一条件 law 派生量的依赖松弛。

144 对 first-flag=0/+ 的同 bin upper 证书有 96 对完全相同，lower 有 84 对相同；所有独立 anchors 均为零。
这不证明真实函数相同；只说明对这些抽象行，再强制两次使用同一当前极值分配没有额外收益。
不同 first-flag 的 bin 内条件 gap 分布通常不同，不能无证明地强制它们有相同平均 continuation。

## 3. 缺失的真实约束

固定同一输入 gap \(g\)、prompt 及物理参数，设
\[
 F_k(g)=P_g(N\ge k+1),\quad
 P_0=1-F_0,\quad P_n=F_{n-1}-F_n\ (n\ge1).
\]
所有 \(F_k\) 的 C/D CDF 输入已经在原 cache。源公式是
\[
 F_k=D(-kb)+\exp(2m(g+kb)/q)\,[1-C(kb)].
\]
原 count 树只保留各 \(P_n\)、\(\sum_{0}^{7}P_n=1-F_7\)、
\(\sum_{1}^{7}P_n=F_0-F_7\)，却没有保留中间累计质量。
只新增
\[
 \boxed{\sum_{n=2}^{7}P_n=F_1-F_7,\qquad
        \sum_{n=3}^{7}P_n=F_2-F_7.} \tag{1}
\]
CDF/exp 输入区间以原整 input bin 为域。必须计算整个表达式的外包，不能只在两个 g 端点求值或假定复合单调。

这是 count 截断 0…7 内的质量，未把 \(N\ge8\) 当成零，也不另补一次 tail。
每个 count 的 retained gap bins/outside 仍在它的同一子树内；outside 单 count 的原界不变。
式 (1) 是无条件于 count flag 的同一物理 row 约束；不把 \(1-\delta_s\) 分别强加给 zero/plus。

## 4. 一个已存上界极值确实违反 (1)

原 joint prompt10：`d0d06f611b8185238a1895fd1c0bce274607b6c5`；
其原 coarse 输入：`9746f470b5576302f82ff52e2982368463bfa869`。
terminal row0 的 upper 证书为 `ULUIUUUUUU`，顺序
root,count0,plus,count1,count2,…,count7；所以 count2…7 均取原 upper。
四个原字满足严格有理比较：
\[
 P_0^U>.58289,\quad P_1^L>.30271,\quad
 P_2^U>.114337,\quad P_3^U>.001410.
\]
原代码的同一有向 80 位运算给
\(P_0^U=\operatorname{RU}(1-F_0^L)\)、
\(P_1^L=\operatorname{RD}(F_0^L-F_1^U)\)，这两个端点未触发 clipping。
由两次 round 的方向与此量级的 ulp，
\[
 F_1^U<.114400+10^{-80},\qquad
 (F_1-F_7)^U<.114400+2\,10^{-80}.
\]
但该已保存极值的 count2…7 质量大于 .115747，违反新上界超过 .0013。
这里只读原证书/decimal 字；没有重新解 LP。

此 row 的 TEXT 是 wrong channel，terminal 权重随 count 严格增加。
旧 upper 令全部 count≥2 取各自上端，count1 为内部质量。
因此其上界最优分配被 (1) 排除；新终端 LP 上界严格变小。
这是一处真实、严格的局部收紧见证，不保证传播到 mixture 后足够判号。
parent validator 会对这份原输入及新 tail2 界作同一精确排除比较，不新增 LP。

## 5. 嵌套树及界的方向

新树是：root 的 children 为 count0 与 plus；plus 为 count1 与 tail2；
tail2 为 count2 与 tail3；tail3 为 count3…7。
continued-tree 中每个 count 原有的 retained/outside 子树完整保留。

把新树分配投影到旧 leaves，它满足全部旧约束；只增加 (1) 的两个节点。
故新 feasible set 是旧的子集；固定 leaf weights 下，最小值不降、最大值不升。
新 terminal interval 再作为非负线性 continuation 的 child：逐层保序仍保持外包。
最后与原 v4 同一 retained/joint/完整 mixture 的历史界相交，空交立即失败。

这一论证不把 cached interval 的各端点说成同一个真实 g 可同时达到。
它只是进一步约束外包；不同 g-bin 及物理函数依赖仍有松弛。
旧 LP 的 lower/upper primal 是抽象矩形递归模型的可行见证，不能称为另一个满足全部解析物理式的真实环境。
只重复求解完全相同旧约束不能关闭正负号；新约束正是在利用此前未用的原信息。

## 6. 最小实现与固定规模

`joint_subtree_rows.py` 只加 optional count_tails 模式、两个 cached F 差与两个 branch。
九个 gap rows 开启；initial row 保持原模式。排序、贪心、Fraction、证书解码、精度、候选系数均不改。
`tighten_joint_subtree.py` 只接新模式/计数和原 v4 同量历史交集。

| 项目 | 原 v4 | 新候选 |
|---|---:|---:|
| prompts / bins / original count domain | 16 / 9 / 0…7 | 相同 |
| LP / 两端 exact extrema | 448 / 896 | 相同 |
| leaves | 22,176 | 相同 |
| nodes | 27,216 | 28,080 |
| 每棵最大 depth / leaves / nodes | ≤6 / ≤80 / <128 | 相同限制 |
| cached image exp evaluations | 1,088 | 1,120 |
| 新增 image exp | — | 32 |
| 原 cache 唯一 CDF entries | 12,208 | 相同 |
| 新 CDF / mesh / actor / RNG | 0 | 0 |

每 prompt 27 个 count-bearing tree 各增 2 node，外层 18-leaf tree 不变：总加 864 node。
最深路径 root/plus/tail2/tail3/count/retained/gap 为 depth6。
full 的 8 rows 已有 image0…7；最后非 full row 仅补 image1,2，所以每 prompt 加2次，共32。
额外的 F1/F2 只查原 cached C/D 值，不生成新的 argument。
只有两层；不同时加 6 层导致越过原 depth cap，不加入其他 McCormick/跨 count outside/新 moment 条件。

## 7. 执行与原件合同

全新 TASK `/Users/qianqi/HeptaRuntimeTasks/ndu-teacher-joint-subtree-tightening-20261217-v5`。
原19输入逐 byte 身份不变；仅新增原 v4 result 16,630 B：20输入合计5,254,483 B，单独快照/计账。
新 source closure、runner、stage、4个 UTF-8 bundles 都须首跑前冻结；从同一已核 bytes compile。
旧 v4 及更早 failed/inconclusive 原件不修改、不替换、不重放。

沿原门：parent whole60s；child CPU30/31；共享 cleanup2s；nice15；Mac3.9.6；
RSS 为 parent+child 已观察峰值和256MiB，不伪称 AS/cgroup 隔离或单核 affinity。
child 只收 remaining duration、本地 rebasing；parent 原 deadline 始终有最终权威。
每 prompt64KiB、独立 exact anchors32KiB、child payload1MiB、新 task输出2MiB、原 staging/source cap均不提高。
保持完整 primal/constraint/objective/allocation hash；新增 node 也须完整恢复/逐 bound 检验。
原实际 v4约3.89s仅作资源规划依据，不能预报此次一定成功或 wire 一定 fit。
失败保留所有 partial、source/inputs 前后身份、组回收和 stderr；不得重采、扩 cap 或自动再跑。

父子都核 448/896/22176/28080/1120/32/144 tail rows/288 tail intervals；
禁止新 CDF 的原 guard 保持。零收益改善或仍 inconclusive 是合法数学输出；
`accepted=false`、F64 sampler error/statistical/natural acceptance=false 始终保留。

## 8. 如果仍跨 1

先保留实际新宽度；不得因为希望正号而改 candidate、seed、网格或筛选 prompt。
下一缺失信息是 bin 内 continuation 与 initial density 的耦合，而非再算同一 CDF。
一种合法进一步路线须先证明 density-ratio 或导数/moment 包络；它们可保持原网格，但当前未实现、未核预算，不能写成此次已经采用。
本次只关闭有精确原极值反例支持的两层 count-tail 缺口。

## 9. 固定源

原 row `c3e5c74bf0b0dd675aad08f984d28cd745a5e6c8`；
primitive `44ce191bc6aa9abd3ad7816218f32cae67a0b1bc`；
v4 helper `b7c5fcab474ae4af1020291de98ddfd35746d4e5`；
v4 main `d353649039662459b09c1b76c643ef5d926926de`；
原 joint proof `61bcefed077c3d487dd91ee072ae5c8d76c3bb7d`；
codec `c53f8f4a9ec251efdd818963203d0e97c49fdead`；
原 runner `9d26584a2c4e7b4c43863f2259e674e9d4241b92`；
原 index `e4bc4bff71080471953ccda467009932ab7c0b1d`。
新源及本页的完整 bytes/SHA/Git 身份由冻结 source manifest 列出；此页不自证执行身份。
