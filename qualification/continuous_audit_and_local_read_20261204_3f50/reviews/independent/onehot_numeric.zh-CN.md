# LocalRead onehot proposal 五路径独立源码审查

结论：在本次完整增量与列明依赖范围内，**没有识别出确定的静态阻断**。该结论仅允许后继显式组合与原始资格门；没有运行 Rust、formatter、Cargo、项目测试、模型或数值验证程序。五个新增测试仍是定义。新返回值是数值 artifact 和 DENY_ALL 证据，不是原 learner Candidate、journal completion、ModelUpdate 许可或默认 solver 切换。

## 一、确切范围与机械复原

审查对象为 `local-read-onehot-proposal-source-v1/prefmt-v1`。已全文读取 29,768 B patch、三份新增 Rust 正文、五个测试和 IMPLEMENTATION_NOTES；读取原 ridge 的 shape/target/batch validation，原 action binding/context，原统计形成与证书、Dual 成本、solver 条件门，以及完整 LocalRead codec。各依赖的全文/局部范围见 SOURCE_READBACK 与 DEPENDENCY_READ_ADDENDUM。

独立核对五个 after、两个 before 的 size/SHA256/Git blob；两个 before 均匹配 root V4 的具体投影，三个新增路径在该完整记录表和 retained original 集合中缺席。未把局部目录缺席扩展成远端文件系统证明。用原 before 与实际 after 独立生成的完整 unified patch 逐字等原 patch：**602 增加、0 删除**。

两份旧文件只插入模块声明和显式 exports。原所有行、函数体、legacy plan、Dual、solver、certificate 和 journal/completion 路径没有变化。这个属性由完整前后字节和全补丁验证，不是只搜索了函数名。未运行作者 STATIC_READBACK 脚本。

## 二、有限域与真实 parent 绑定

入口先验证新 plan 和 row shape/budget，再要求 parent 的 d=64、action width=3、encoder 为原 LocalRead feature-space digest。binding 的 ordered candidate ids 必须逐项为 `read_primary/read_backup/stop`，source width 64，且 recipe 必须是原明确的 numerical shared batch 域；旧 sparse recipe 不会被“二者任选”地接纳。

随后原 `supervision.context_digest` 重新检查整个 canonical parent artifact、完整 binding、source/head scope、route/target/action semantics。原 sample validation 检查非零 row/source digest、每个 row id 唯一、genuine owner batch 的 encoder/generation/cell membership 与维度，以及真实三项 onehot targets。新逐值循环又要求 feature 正好一个 Q，其余为 0，且坐标在 2..17。

完整 codec 的实际公式是：Initial 为 0/1；Observed 一步为 2+4p+2a+e，两步为 10+4p+2a+e，所以接受列恰好是 16 个 Observed 数值类。codec 自身还验证 step/mask/prior 等字段；本数值函数只验证已经投影出的数值形状，不声称从向量恢复真实 exec、teacher 或权限。受控 fixture 从纯 codec 形成一份真实 SharedEncoderOwner batch，也不会变成 Core observation capability。

C≤16 是 distinct class 数；样本仍可有 n≤31 个不同 row id，包括同 class 的不同实际观察。不能把 C=16 误作只允许 16 行，也不能把不同 row id 当作 train/retention numeric-disjoint 的替代证明。后继 learner 必须继续原划分和当前 source 门。

## 三、共享 bias 的闭式推导与一次完整参数量化

令 Q=2^24、L=ridge_q24、λ=L/Q。对一个 action，class c 有 n_c 行，target tick 总和为 Q·t_c，父 weight/bias 为 W0_c、B0。代码先以整数形成：

\[
R_c=Q t_c-n_c(W^0_c+B^0),\qquad D_c=n_cQ+L.
\]

这是原 unit-row SUM squared-error 加 λ 对全部 action weight 和 bias 的 parent-centered 正则。对非空 class 的一阶条件为：

\[
(n_c+\lambda)\Delta W_c+n_c\Delta B=R_c.
\]

消去各 ΔW 后，共享 bias 的解为：

\[
\Delta B=Q\frac{\sum_c R_c/D_c}{1+\sum_c n_cQ/D_c},
\qquad
\Delta W_c=Q\frac{R_c-n_c\Delta B}{D_c}.
\]

实现与此式逐项一致。因为 L>0，分母正且 Schur 项至少 1；未出现空数据返回 parent、adaptive ridge、第二个 solver 或重试。没有观测的列其最优 correction 为 0，代码保留父字节。

`bias_delta` 保持未量化，weight correction 使用同一个未量化值。每个最终参数只对 `parent + correction` 调用一次 round，再检查有限性、原 ±8Q 参数范围和原最大 delta。没有先 round correction、没有把量化后的新 bias 倒回 weight 方程，也没有 clamp。

五测试中的独立有理数可手推核对：

* 单行、零父、λ=1：affected W=B=1/3，tick 均为 5,592,405。
* W0=B0=1 tick、off-target、λ=2：ΔW=ΔB=−0.5 tick，完整参数 +0.5 tick 应 round 为 1。先 round correction 会错误地产生 0。本测试正针对这一差异。
* n2=2、n3=1，action0 的 W0_2=1/2、W0_3=−1/4、B0=1/4：ΔB=1/13，故 W2=8/13、W3=−15/52、B=17/52。action1 为 −2/13、5/13、3/13，和测试常量吻合。

这些是源级代数检查，没有冒称执行后的浮点结果。整数 R、D 转 f64 精确，不意味着后继 division/sum 等于实数正确舍入；最终接受仍靠原整数证书。

## 四、整数范围、完整 head 与冻结尾部

在 n≤31、|parent parameter|≤8Q、onehot target 条件下，|R|≤31·17Q<2^34。D≤(1,000,000+31)Q<2^44。代码的 u64/i64 加乘在这些先行门下有明确界，R/D 的整数量转 f64 都小于 2^53。后续有限分母与有限值不会引入任意 overflow 路径；最终参数转换还在 ±8Q 内再次拒绝。

候选从父完整 weights/bias clone 出发，仅更新三条 action 行的非空 Observed 列与三个 action bias。value 行、uncertainty 行、其所有 bias、abstain threshold、所有未观测列均保持原字节。head id/encoder/宽度保留，generation 用原 checked next；canonical head digest 与 `CellHeadV1::new` 使用完整 layout。

这里冻结参数不等于证明每个 native readout 都可用。原 `evaluate` 仍检查 fresh generation/cell/encoder、输出范围、非负 uncertainty 与 abstain；更新共享 action bias 会影响未训练的类。当前数值提案不包括后续 retention，也不证明未观察状态的 argmax 学会任务。

## 五、成本门与数组生命周期

新成本是独立计数箱和逻辑数组上界，不能叫实际收费、CPU、FLOP 或 RSS。令 C=min(n,16)，p=65、k=3。按实际循环重计：

| 部分 | 上界 | 来源 |
| --- | ---: | --- |
| 严格 feature 检查 | 64n | 新单热循环逐值检查 |
| proposal products | C+3(4C+1)=13C+3 | nQ；每 action 两个 R 整数乘积、一个 bias Q 乘积、weight 的 n·δB 与末次 Q |
| proposal divisions | C+3(2C+1)=7C+3 | Schur、R/D、bias、weight |
| statistics products | 4420n | 原 p(p+k) 完整 moments 循环 |
| certificate products | 13065 | 原 kp(p+2) |
| bound squares | 195 | 原 kp |

counts 64、targets 64×3、denominators 64、单个 action residual 64，共 3072 B；完整五行 head weight/bias 数组 2600 B，proposal 数值数组上界为 **5672 B**。不是每个 n 都比旧 Dual 更小：n=1 的旧 proposal bound 为 4776 B。

`propose` 返回后局部 counts/targets/denominators/residual 数组离开其作用域，再分配原 dense moments。原 statistics bound 是 76960+96n；certificate bound 是 **150840+192n**，已经包含当时保留的 parent/candidate、moments、row commitments、residual 及保守一起计数的 digest buffer。它在 n≥1 时覆盖 proposal bound，所以 `max(proposal,certificate)` 合理，无需把两个不同时存活的阶段求和。n=31 时该数值 payload bound 为 156792 B。

本声明依旧排除 caller 持有的 batch、身份编码、分配器开销、容器 header 和 scalar locals。当前预算在 proposal 数组之前 admit；不是在已求解之后才补账。七个预算逐一不足一单位的测试是 meaningful admission negative，没有修改原成本或原门来通过。

## 六、原整数证书与新接受域

候选产生后，代码从同一 borrowed row 集合调用原 `CellHeadActionOnlyStatisticsV1::from_samples`；它保存完整 parent/context/row/content identities，重新形成原 Gram/RHS，再调用原 `certify_affine_gap`。没有从公开 receipt 字段直接接受一个 certificate。

原证书检查 adjacent generation、同 cell/encoder/shape、完整 frozen auxiliary rows 与 threshold。残差仍为原 checked i128 形式 `W*S + Q*(L*(W-Wp)-T)`，非负平方上界向上取整；阈值比较用原 exact binary-scaled 方法。plan 与 certificate 使用同一个精确 L，没有把 f64 ridge 四舍五入后混成另一个目标。plan digest 的拼接项是固定 domain/固定 feature digest/固定 recipe 文字和固定宽度整数，没有本轮 Db 那种多个未知长度身份字段的 framing 歧义。

两条重复 class、L=1 的例子有明确新接受域：原 K=[[2+1/Q,2],[2,2+1/Q]]，条件数 1+4Q，超过旧 10^6 门。闭式结果两个 affected tick round 为 Q/2；此实际量化候选的原残差只有两个 Q²/2 分量，所以 gap bound 恰为 2^-25。测试要求 2^-24 可接、2^-26 必拒；它没有取消旧 K 门，而是显式使用另一个 proposer 并继续原整数 bound。

该证书是实数 affine SUM-ridge 的 suboptimality 上界，不是 native 截断输出损失、retention、外部任务质量、teacher 真值或 useful-work 证明。新 Fit 的私有字段和独立 profile 也没有提供转换成旧 DualFit/Candidate/completion 的入口。

## 七、测试与后继资格边界

五个定义分别覆盖完整参数末次量化/auxiliary 冻结/cold artifact、非零 prior 与 shared bias、不同接受域仍受原 certificate、foreign encoder/非法 onehot/重复 row/空行/32 行、各预算及原参数/δ/L 门。测试使用真实 SharedEncoderOwner；没有伪造 private batch。所有测试与旧 Dual artifact 对照仍待实际 runner，不能从本审查写成通过。

Rust 接口方面，新 onehot 是原 ridge 的 child，能够使用其 crate-visible/private parent imports；types child 通过其父作用域访问 alias；所有新 exports 都有声明，五个测试落在独立 `_tests.rs`。未见确定的 visibility、move 或泛型接口阻断；这不是编译替代。

后继 durable owner/codec/retention/ModelUpdate/Worker 仍须单独 typed 新分支、完整前后身份和原门。不得把返回 artifact 的这个首片叫生产学习闭环；也不能用它替换已冻结的原默认 Dual 或借旧 397/Worker 结果作为新 profile 的资格。
