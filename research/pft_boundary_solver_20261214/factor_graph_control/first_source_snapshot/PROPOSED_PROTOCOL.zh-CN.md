# 三个固定模型的 exact factor-graph 首验协议

2026-12-14。root 已同意按此范围编写候选 core/qualifier，**在 root 读代码并明确回 message 前，不运行科学资格**。本目录尚未获得任何实验通过结果。父目录原始源码快照不改。

## 固定模型和解释

所有状态标签均为有限离散参数编辑状态；没有 LLM checkpoint、teacher、GPU 或真实 owner 操作。参考初态、generator、时间和因子均已知。采用标准库 Fraction，zero epsilon、数值裁剪、改 loss、后调比较容差均不允许。

### A. `binary_chain3`

三个二状态 Cell，单位双向 flip generator `[[-1,1],[1,-1]]`。时间单位 `Delta=log(2)/2`，n 个单位的精确核是 diagonal `(1+2^(-n))/2`、off-diagonal `(1-2^(-n))/2`。

两个 likelihood factors 的 scope 为 `(0,1)` 和 `(1,2)`，各在两变量相等时为 1、不等时为 1/2，g 的解析下界为 1/4。消元顺序固定 `[0,2,1]`。剩余 1 个单位时枚举 8 个 current snapshots；另在剩余 2 个单位、初态 `(0,0,0)` 做 endpoint 分布和两步路径分解。

预先手算：一单位时 `h(000)=43/64`，`M0=(47/64,31/64)`，Cell0 `0→1` rate=`35/43`；将远端 Cell2 改为 1 时 `h(001)=35/64`，`M0=(37/64,29/64)`，rate=`31/35`。错误乘独立 factor expectations 给 `169/256 != 43/64`。两单位初态 normalizer=`151/256`。

### B. `ternary_cycle4`

四个三状态 Cell，状态 indices 0/1/2 对应 -1/0/1。reference generator 为父模型三状态 birth/death 基矩阵乘 rate `[1,2,1,3]`；时间单位为 `log(2)`，使用父模型已给出的谱投影有理式，候选源码独立实现该公式，不调用父科学入口。

四个 pair factors 的 scope 为 `(0,1),(1,2),(2,3),(0,3)`。令 `s=(0,1/2,1)`，factor 是 `1/4 + (3/4)s_i s_j`。每个表显式为：

```text
1/4  1/4   1/4
1/4  7/16  5/8
1/4  5/8   1
```

四个数值相同的表有不同 factor ID，必须全部保留乘积 multiplicity。g 下界为 `1/256`。order 固定 `[0,1,2,3]`，剩余一个时间单位，三个 snapshots 固定 `(1,1,1,1),(0,1,2,0),(2,2,2,2)`。

### C. `zero_unary_disconnected`

三个二状态 Cell，reference 与 A 相同，剩余时间为 0，kernel 为 identity。终端有 scope `(0,1)` 的相等/不等 factor `(1,1/2,1/2,1)`，以及独立 scope `(2,)` 的 factor `(1/3,1)`，解析下界 `1/6`。order `[0,1,2]`，snapshot `(0,0,1)`。

正确结果为 `h=1`，`M0=M1=(1,1/2)`，`M2=(1/3,1)`，三个当前 flip rates 依次为 `(1/2,1/2,1/3)`。未来 unary 中含零项；posterior/unary 的错误恢复法会遇到 `0/0`，但 reverse sum-product adjoint 必须返回上述正确替代值。此模型同时覆盖 disconnected scalar roots，不能把 component normalizer 丢失。

## 预定表示成本

下表为 scope 手工消元得到的数值，在任何资格执行前固定。Separator entries 包含各 bucket 生成的 scalar root；通信列单列 component roots。

| 模型 | width of fixed order | max bag entries | sum bag assignments | generated separator entries | 非根 table 通信：forward+reverse | component scalar combine 通信 |
|---|---:|---:|---:|---:|---:|---:|
| A | 1 | 4 | 10 | 5 | 8 rational entries | 0 |
| B | 2 | 27 | 66 | 22 | 42 rational entries | 0 |
| C | 1 | 4 | 8 | 4 | 4 rational entries | 4 rational entries |

C 采用显式虚拟 scalar coordinator，因此两个 root 各发一 scalar、各收一 scalar adjoint；这是一种计数清楚的逻辑放置，不声称最省物理通信。每个 Cell 持有自己的 unary/bucket，原 factor 静态安置费用另记。

资格报告实际 Fraction 加/乘/除次数、index 投影工作数、各 message 的实际 numerator/denominator 最大 bit 长度和规范 JSON payload bytes。Arithmetic operation 数不当 CPU time；message values bytes 不当 WAN 总流量。首版直接 projection 计算有额外 `O(|scope|)` integer index 工作，不能藏进常数。

## 固定核验门

1. 核的 shape、非负、行和以及 reference semigroup 的小整数时间组合，全部 exact。所有 likelihood 表逐 entry 满足预先声明下界。
2. 每个指定 current snapshot：bucket h 与独立 dense 原始终点枚举完全相同；所有 M_i 的全部 entries 与排除 unary_i 的独立枚举完全相同。
3. 每个 i 的 `dot(unary_i,M_i)=h`，所有候选本地状态的 H_i 与独立替换 snapshot 后 dense h 相同；当前所有 reference edges 的受控 rates exact 相同，保持支持和 epsilon 比值界。
4. 所有小模型终点：逆消元 conditional 概率乘积精确等于 `prod p_i * g / h`。零质量 branch 不做非法 0/0；不是用 Monte Carlo 频率检验抽样。
5. A 的 horizon 2 初态：枚举 8×8=64 条两步联合路径，比较 `joint endpoint weight × independent local bridges` 与 `reference path weight × terminal g/h0`，总概率恰为 1。此计数只是一模型的完整小网格路径枚举。
6. 保留 A 的 overlap-factor 错乘和远距离 controlled rate 反例；保留 C 的 zero-unary 反例。四个 B factors 全部同值，漏掉或按数值去重必须被独立 dense 目标发现。
7. 独立 exact categorical 边界检查固定概率 `(1/3,1/6,1/2)`，bits 为 `111010`：前三 bits=7 因 D=6 拒绝，后三=2 接受，选择 index1。只检生成逻辑，不声称验证随机源。
8. 零 scalar combine 的纯代数检查固定 `[0,2,3]` 和 `[0,0,3]`：排己 products 分别为 `[6,0,0]` 与 `[0,0,0]`。这不是额外训练/CTMC模型；用于前后向算法的无除法零值处理。
9. 桥的额外信息成本采用 THEORY 第10节固定二状态概率 `p=(3/4,1/4),g=(1/2,1),pi=(3/5,2/5)` 的 exact 权重与 log 系数身份；不执行浮点 log 判定、不计为第四个 CTMC求解模型。有限桥 rate 发散/有限 KL 的推导保持解析证明，不假装 Fraction 算出了 log/连续跳时。

## 有限输入与 transcript 拒绝门

限定最小必要拒绝：重复原 factor ID；factor table 长度与 scope 不符；非 stochastic unary；order 缺变量；bag-cap 小于实际需要；负 likelihood entry；消息共同 snapshot/预定 scope 不符；同一 message key 重复或缺失。这些只测试不同拒绝原因，不增加数学模型数量。合法消息内容被恶意重写并重新摘要，不会由消息身份门自动证明数值正确；报告仍限定来源真实性。

core 只接受有限 exact rational 表。空分母和负分母由规范 parser 拒绝；没有随机 fixture 搜索或更改目标直至通过的流程。保持所有原始失败和修改原因。

## 冻结、执行和状态

先由 root 读候选 core/qualifier。获准后冻结 source/protocol/fixed inputs 和首源快照，再只运行一次本地精确资格，保存 stdout/stderr、result 和 source SHA。代码有错误时保留首次输出，修正后使用明确新版本，不覆盖旧失败。

本轮首先关闭 algebra/shape/zero/snapshot 与表示成本问题；没有额外云资格的预授权。是否用 Colab 复算由实际剩余风险决定，不开长实验凑时长。结果不得表述为所有 terminal factors 都小树宽、controlled Cells 独立、隐私已解决或完整 LLM 训练已完成。
