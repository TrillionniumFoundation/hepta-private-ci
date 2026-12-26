# Exact factor graph 原型：待审算法与接口

状态：设计稿；没有本目录实现或科学执行。此文件对应 THEORY 的式 (2)–(8)、(17)。建议首版使用 Python 标准库 `Fraction` 与显式 dense factors，计算图大小先检查再分配；不调用父目录 `finite_control.py` 执行任何模型。

## 1. 最小数据结构

`Variable(id, cardinality)` 的 ID 为稳定整数，显式给出值域 `range(cardinality)`。`Factor(id, scope, values)` 的 scope 是严格递增 ID 元组，table 使用按 scope 依次展开的字典序；最后一维变化最快。空 scope 为一个 scalar。每个 table 的长度必须精确等于该 scope 的域大小乘积。

数值输入只接受规范有理字符串 `numerator/denominator`，分母正、分子分母互素；不允许 float、NaN、隐式近似或从分母小数猜测真实参数。内部统一 `Fraction`。Likelihood factors 在首版必须逐表满足明确的 `0<epsilon_a<=value<=1`；unary rows 非负、行和恰为 1，可以有零项。

所有 factor ID 唯一；同值表允许有不同 ID，代表目标明确包含两次乘积，不能静默去重。所有 scope 变量存在，order 必须是变量 ID 的全排列。Likelihood factor 与 unary 身份不同，反向只把指定 unary 的 adjoint 当 M_i。

输入还包括：确定 snapshot、剩余时间的精确符号标签、各 local kernel 的精确矩阵、各 local generator、显式 elimination order、局部允许支持和 declared table-cap。没有自动选择 treewidth 最优顺序的声明。

## 2. 编译计划先检查范围

仅操作 scope，不先求数值：

```text
pending := 原 likelihood factors + 每 Cell 的一个 unary
for v in elimination_order:
    bucket_inputs := 当前所有 scope 含 v 的 factors
    Bv := 这些 scope 的并集
    Nv := Bv 去掉 v
    在分配任何消息表前检查 D(Bv) <= declared_bucket_cap
    记录 Bv、Nv、输入引用、各 projection 的 strides
    移除这些输入，放入一个 scope=Nv 的输出引用
最后留下若干空-scope component scalars
```

每个输入或中间 factor 只被一个 bucket 使用。这里采用“消去当前变量相关全部 factor”的表述，与 earliest-variable bucket 放置完全相同。每个变量有 unary，因此 bucket 非空，且 Bv 一定含 v。

计划输出 `observed_induced_width=max(len(Bv)-1)`、每个 `D(Bv)` / `D(Nv)`、总输入 table entries、separator entries、因子 visit 数和依赖树。不把这个值冒称为最小 treewidth。首验使用足够小的固定 cap，超限输入应在分配前明确拒绝。

## 3. 前向数值执行

所有输入表保持可读，生成消息表初始化为 exact zero。

```text
for bucket in elimination_order:
    for b in assignments(Bv):
        values := 每个输入 factor 在其 scope 投影下的值
        product := 依次相乘 values，空乘积约定 1
        output[index(b projected to Nv)] += product
    保存 output，以及本 bucket 的输入引用
h := 所有 component scalars 的乘积
```

这个版本不保存整个 `product(Bv)` 表，按 assignment 流式计算，因此存储只需原表、separator messages、adjoints 和当前 prefix/suffix。为了辅助审阅可记录实际加/乘次数、每个 message 的 shape 与字节序；不要为了加速改变目标或做阈值裁剪。

## 4. 所有排己量的反向执行

每个 factor entry 初始化一个 exact-zero adjoint。对 component scalar，先用 prefix/suffix 得到最终 h 对它的导数，不能用 `h/component`。然后按逆消元顺序：

```text
for bucket in reversed(elimination_order):
    for b in assignments(Bv):
        a := adjoint_of_output[index(b projected to Nv)]
        value[l] := input_factor[l][index(b projected to scope[l])]
        prefix[0] := 1
        prefix[l+1] := prefix[l] * value[l]
        suffix[q] := 1
        suffix[l] := value[l] * suffix[l+1]
        for l in range(q):
            grad := a * prefix[l] * suffix[l+1]
            adjoint_of_input[l][index(b projected to scope[l])] += grad
M_i := adjoint_of_original_unary_i
```

没有 unary 除法，没有 factor 除法，也没有归一化消息导致的遗漏 chain rule。每个 unary 的不同 entries 是不同代数输入，即使数值恰好相同也不能按数值合并它们的 adjoint。

对每个 i，先检查 `sum_z unary_i[z] * M_i[z] == h`。再计算所有需要的 `H_i(j)=dot(kernel_i[j],M_i)`；当前状态分母必须严格正，并满足解析 epsilon 下界。按已声明 reference edge 支持输出 `A_i[x_i,j] * H_i(j)/H_i(x_i)`；零 edge 不新增，diagonal 最后由退出率负和得到。

输出包括 `h`、全部 `M_i`、全部当前 allowed rates、计划成本计数、每个消息最大 numerator/denominator bit 长度与 canonical payload bytes。输出变量名应区分参数势、参数概率与权重值，不把 h 或其 log 当权重。

## 5. endpoint-only 模式

相同前向 plan/table 可以支持逆序抽样而不做全部 cavity reverse：

```text
sampled := empty assignment
for bucket in reversed(elimination_order):
    separator := sampled restricted to Nv
    weight[z_v] := product_of_bucket_inputs(z_v, separator)
    check sum(weight) == output[separator] > 0
    sampled[v] := exact_categorical(weight / output[separator], bit_source)
return sampled
```

Disconnected components 按各自 normalized conditional 分别抽样；joint target 在这些 components 间因原 graph 不连通而可分解。上述 conditional probability 的乘积必须与 `g(y)*prod_i p_i(y_i)/h` 逐终点完全相同，这个精确恒等式作为首验；不以随机频率接近作为证明。

`exact_categorical` 通过公共分母、整数 cumulative weights、无偏 bits 和 rejection 生成 integer U。只允许正总质量；零权重分支不被选择。随机源作为显式参数；本设计不解决生产多方随机性或可信抽样问题。

抽样完成后，若需要路径，向每 Cell 分发自身 target，并使用本地 reference bridge。首版只返回 endpoint 分布/条件表及小网格桥恒等式；不实现近 T 无界瞬时率的生产跳时模拟，不把 path law identity 改写成 controller 可见 target 后没有额外信息费用。

## 6. 逻辑消息协议

首版只生成和验证有向 tree 消息 transcript，不发网络、不修改 runtime 或 HIA branches。原 factor 放在其 compiled bucket owner；各 Cell 自身 unary 在自己的 bucket。消息共同字段：

```text
schema
model_digest       # variables, kernels/generators, terminal factors, order, owner map
epoch
time_key           # exact symbolic remaining-time identity
snapshot_digest    # ordered unary commitments + model/time/epoch
phase              # forward, reverse_adjoint, or reverse_sample
source_bucket
target_bucket
scope              # 必须等于 compile plan 的预期 Nv，含顺序
values             # forward/adjoint exact canonical table
assignment         # 仅 reverse_sample 使用，不能混同 values
body_sha256
```

接收端核对当前编译计划中的方向、phase、scope/order、长度、唯一 message key、共同 snapshot 与 body 字节摘要。前向完整依赖到齐才计算下一 bucket；反向只接受已发消息对应的 adjoint/assignment。缺失、重复或异步 epoch 不继续给出“完整结果”。

这些校验不证明发送方按诚实本地数据计算了数值，不授予 owner 写权限，也不构成隐私机制。`snapshot_digest` 的 owner-authorized 建立和生产消息签名不在这次小型资格中实现。若以后实际 owner 分布不同，应把原 factor 安置、unary/cavity 转发和网络路由计入。

## 7. 精确对照实现必须独立

资格 oracle 应直接枚举 `z in product(domains)`，从原 kernels、terminal factors 计算 g、h 和 M；不能调用被测 elimination 或其 compiled intermediates。Cavity oracle 对固定 z_i 枚举其他变量，并显式排除 unary_i。Rate oracle 应独立枚举 `h(x with i replaced by j)`，避免同时复用被测 M 的错误。

Endpoint oracle 直接使用原 g 和各 reference unary；逆序 conditional-product verifier 则使用被测 forward tables。小网格 bridge oracle 直接从整条离散路径 reference probability 条件化 terminal，比较“joint endpoint mixture × local bridge”概率。实际 CTMC semigroup 在预定时间网格给出 exact Fraction kernel，不把 Euler kernel 冒充连续链。

两个 oracle 可以共享 Fraction 和标准库 Cartesian product，但不共享核心 bucket contraction、reverse derivative 或 rate helper。所有首次输出应保留，包括 shape/zero 分母或模式拒绝；协议修改后不能覆盖第一次失败记录。

## 8. 建议文件分工和实施门

待 root 审查后才实现：

- `factor_graph.py`：Factor、scope compile、前向、reverse cavities、条件概率表。
- `qualify_factor_graph.py`：独立枚举、固定反例和 transcript 检查，不调用父科学执行入口。
- `fixed_inputs.json`：协议列出的三小模型、顺序、snapshot、精确时间与 factor tables。
- `SOURCE_MANIFEST.json`、`first_source_snapshot/`、`results.first.json`：第一次执行前冻结并首次保留。

没有为增大通过数量而增加随机案例，也没有当前必要的 GPU、长时实验或重复云任务。先闭合代数、scope 与计算成本，再由实际新增风险决定是否进行独立平台复算。
