# P15 226 参数原生 profile：容量证明到真实前向的接线合同

本文件是实施前合同，配套 Rust 源尚未编译或运行。它承接已完成的四 Cell gain 合法 SSE 容量结果，准备回答另一个问题：把固定系数放到同一个真实动态系统中，用实时状态产生特征，原32条任务的自由前向 CE 和数值轨迹究竟怎样。保存设计上的 `U_new<L_old` 不预先回答这个问题。

## 1. 固定来源与真正缺口

原 `network.rs` SHA256 `249e799bd92716d00b1717f381a1773a24f57e8a137894bb54f991a8acbf4d93` 的 `Network::step` 对所有 Cell 读取同一旧状态：lower 接当前五维输入，upper 接自己的边界、四个 lower 边界以及自己的 Call/Risk 积分。随后统一调用原 reflected law。原 `direct.rs` 的强迫数据使用同样八列，但其 upper 轨迹经过目标干预；它不是新候选自由运行的状态。

原 P15 仅给保存 X 增加边界的二次单项式。本次 SSE 计算固定选中 Cell 4/5/6/7 的面3/3/2/3；后续不得依据 CE 改面、缩放、插值或再拟合。四个 `COEFFICIENTS.f64le` 是本候选唯一 upper 参数输入，属于实际有限向量而非有理最优值的重新转换。

新 Rust 模块直接接真实 `State`、`Fields::observations` 和 `reflected_law_step`，不接保存的 X、目标 drive、未来状态或教师轨迹。输入仍由原 `data.rs` 解码同一32条样本。

## 2. 226 个参数的明确布局

旧模型含166个参数；其中 upper 四 Cell 的八个控制系数共32个是可变域，另外134个冻结。P15 每个 upper 增加15个系数，总增60，因此新 profile 为226个数，而不是在旧166旁偷偷再存完整92个独立可调系数。

| 新数组位置 | 语义 | 与原值关系 |
|---|---|---|
| 0..165中除旧 upper32 外的134项 | lower 输入/控制、八个初始边界、输出头等 | 原 binary64 位完全保留 |
| 24+u | upper bias | 选中向量列0 |
| 48+u | upper self | 选中向量列1 |
| 52+4u..55+4u | 四个 lower 系数 | 选中向量列2..5 |
| 36+2u、37+2u | **实际有效** Call/Risk gain | 选中向量列6、7原位保存 |
| 166+15u..180+15u | P15 系数 | 选中向量列8..22 |

这里 u=0..3，Cell=u+4。位置为零起始，范围端点在表中均包含。

新 profile 的名字为 `hepta.hcsn.reflected-network.p15.226parameter.upper-effective-gain.research.v1`。旧 upper gain 位置曾存 raw softplus 值，现在存有效 gain，故新数组没有旧166字节格式的兼容声明，更不能交给 HCSNQ001 旧解码器。lower gain 的原 raw softplus 语义不变。

这个区别是必要的：原 `coordinates::install` 会进行 inverse-softplus，再由 native 构造器 softplus 回来。通常两者只有近似互逆；本轮精确证明针对已保存的有效二进制系数，不能悄悄改变它们。新 profile 直接采用有效 gain，保持每项 bits；对有效 gain 的下限仍严格使用原 `1e-8` binary64 值，不裁剪。旧模型完全不变。

## 3. 实时23列的精确语义

令 `n_j=2(b_j−LOW)/SPAN−1`，用进入当前 step 时的真实旧状态计算。每个 upper 的原八列为
\[
x=(1,n_{4+u},n_0,n_1,n_2,n_3,-Call_u,Risk_u).
\]
Call/Risk 必须是原 frozen `Fields` 对当前真实人口、age 和边界的观测，不能由保存设计逐行回填。

令 `v_j=clip(x_{j+1},-1,1)`，j=0..4。P15 的固定列序为
\[
(v_0^2,v_0v_1,v_0v_2,v_0v_3,v_0v_4,
v_1^2,v_1v_2,v_1v_3,v_1v_4,
v_2^2,v_2v_3,v_2v_4,v_3^2,v_3v_4,v_4^2).
\]
只对这五个新增特征输入做原协议的 clip；原八列、原状态和原 law 不被裁剪。所有输入先要求有限；区间内保持原值及 signed-zero；每个新列做一次普通 binary64 乘法，未调用 fused `mul_add`。

新控制器保留原八项的原算术顺序：bias，合并的两个 phase 项，self，四个 lower 项；最后按固定 P15 列序累加新项。数学上仍是同一个23维线性函数，但不能把原精确有理 SSE 当成部署浮点求和误差的证明。实际 drive/target/velocity 必须原样保存。

新项系数为正零或负零时跳过其加法，保持零扩展的旧路径位级语义；不能仅凭实数“加零”推断 signed-zero 和逐步轨迹不变。

## 4. 两个构造接口、一个真实前向

`Network226::embed_original(&Network)` 把原网络实际 gain bits 放进新编码，并将新增60项置零。它用于资格检查，不参与选择参数。

`Network226::from_fixed_edit(&Network, &[[f64;23];4])` 逐位写入选中的92个系数，检查全部有限、gain floor、原134项冻结和写入后的系数逐位相等。它只构造研究数值模型，不发放来源许可、生产 publication 或 adoption 权限。

`step(&State, [f64;5])` 真实计算观测、控制和原 law。所有 Cell 仍读旧状态；没有 lower-then-upper 新调度，没有当步新增上下文消息，没有改变初始状态。输出含真实 Step、实时23列和 clip flags。

`forward_observed` 从原初始边界和 deposit 构造新状态，按80个真实输入迭代。观察器保存初始状态和已完成 step；它不能传入替代状态。最终八维 readout features 与10 logits 使用原冻结90个头参数和原累积顺序。

## 5. 资格检查必须先于新候选 CE

同一二进制、同一输入、同一平台下，先对全部32例运行原166模型与零扩展226模型。逐位比较初始状态、80步全部人口/边界/age/escape、observations、drive、target、velocity、events、returned-upper、实时23列，以及最终 features/logits 和累计诊断。profile 字符串不同是明确编码差异，不当成数值差异。

只有32例全部通过，才执行一次固定候选226的32例前向。它仍须保持 lower 四 Cell 的全部状态及控制位级不变；旧源码中 lower 不读取 upper，这一检查能发现扩展接线错误。新候选 upper 的差异是本次要观察的真实结果。

这不是独立科学确认集：这些样本参与过原目标、保存设计和 SSE 拟合。原历史 baseline CSV 只作出处和跨执行对照；当前原166与零扩展的位级一致性是同一执行的严格门槛。不得调容差来掩盖该门槛失败。

## 6. 成本、有限轨迹与分布式边界

完整路径包含96个真实前向：32个原模型、32个零扩展资格、32个固定编辑模型；共7,680个80-step网络更新。另有32次原初始状态构造用于保存/解释原 trace，总初始状态构造128次。固定3个网络构造器各建立自己的 Fields；其费用计入事件。

P15 每个 upper 每步15个乘积，共60个/网络步。原轨迹新增特征的只读记录、零扩展和编辑模型各生成153,600个特征乘积，总460,800个。新增权重乘加按实际非零系数记录，零扩展不虚算执行了新项乘加。原 Fields、law、deposit 和 readout 的费用都不消失。

模型参数净增加60个 binary64 数，即480字节；每步若直接物化四个23维特征共736字节。这里是同进程耦合研究网络；若部署到分布式 Circuit，旧四个 lower 边界是否已按同一 tick/schema/版本可用必须由消息合同保证。P15 不引入新的观察量，但不凭此证明真实网络通信免费。

统计质量、最大质量误差、最小概率、边界范围、drive/velocity极值、clip次数和失败前缀，都是固定有限轨迹的诊断。它们不能代替联合反馈稳定性、全域收缩、独立泛化或任务级安全证明。

新增 feature/schema 必须新 profile 和新的授权域；此前同 schema g4 的继续训练、R4来源或 runtime slot 资格不能自动涵盖226参数结构。此处没有生产安装代码。

## 7. 状态

本稿与源、输入将在 main 独立目录固定。当前0编译、0新 native 调用、0新 CE；科学运行还需原生编译身份、完整 launcher、资源合同和最终执行 freeze。不得据本稿中的调用计划写成已成功运行。原受约束 SSE 包保持不变。
