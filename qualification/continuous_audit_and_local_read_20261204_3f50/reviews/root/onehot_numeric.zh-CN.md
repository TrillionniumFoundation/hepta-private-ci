# Root 对 LocalRead one-hot 数值提案的完整增量审查

结论：**接受作为后继组合的源码层；没有发现确定的静态阻断。未格式化、未编译、未执行五个测试，不能作为新的原生资格或实际提速结果。**

审查对象为 manifest `e4f52b7158d25d7335aaa7ad800add1b0cb53b7a47dac5c0cfb7c51fe88ab110`、完整 patch `8cd3d0fc5375e4efe4315063b1f5aabe235622964315f9573c445d467ab73d67`。Root 全文读了三个新增体、完整 ridge 体和两个旧文件增量，逐项检查五个测试的构造、阈值与预期值。`onehot-proposal.json` 独立检查所有五个 after、两个 before、三条新路径及完整 29,768 B 补丁；before 对照完整 V4 投影，全部旧行保持，602 增加、0 删除。没有把文件摘要核对当成 Rust 编译。

## 1. 对原问题实际推进的部分

原系统已经使用固定表征上的局部最小二乘更新，而不是对整个基础模型端到端 BP。本层给当前 LocalRead 的有限 one-hot 表征增加一个更专门的 proposer：利用类计数和共享 bias 的 Schur 消元，不再求解原样本核矩阵。它仍然对最终量化结果调用原整数证书。

该变化是明确的新 profile，数值返回值没有强制转换成旧 `DualFit`、旧 condition/residual 诊断、learner Candidate 或 durable completion。默认求解器保持原值。后继真实 Candidate/retention/journal 分支必须分别实现，不能把此层单独称为生产训练闭环。

## 2. 代数、量化及输入域

令 Q=2^24、L 为原 Q24 ridge、n_c 为类 c 的样本数，t_ca 为该类 action a 的 target-one 数量，W0、B0 为父参数的 tick。定义 `R_ca=Q*t_ca-n_c*(W0_ca+B0_a)` 与 `D_c=n_c*Q+L`。Root 独立消去权重后得到：

\[
\Delta B_a=Q\frac{\sum_c R_{ca}/D_c}{1+\sum_c n_cQ/D_c},\qquad
\Delta W_{ca}=Q\frac{R_{ca}-n_c\Delta B_a}{D_c}.
\]

代码逐项实现此式。目标是原 SUM squared loss 加对全部 action weight/bias 的 parent-centered 正则，不是未经说明改成 mean loss、无 bias 或 zero-centered ridge。无观测列不更新，辅助两行与其 bias、abstain threshold 保持原值。

完整参数 `parent + delta` 只在最后 round 一次。计算权重使用未量化的共享 bias correction。代码不先量化 delta，不用量化 bias 重算权重，不 clamp；超出原参数或最大改变量界即拒绝。Root 手算单类 λ=1 的 1/3、非零父参数的半 tick、两个不等频类的 8/13、−15/52、17/52 等有理数预期，均与测试的构造一致。这是代数审查，不是已执行的浮点结果。

数值域限定为 d=64、三条原有序 action、原 LocalRead encoder/feature-space digest、原数值输入 recipe、非零且实际匹配的 scope/principal/binding；样本由原 SharedFeatureBatch validation 再检查。新增逐值检查只允许坐标 2..17 的一个 Q、其余为零。Initial 0/1 和其它 46 个坐标都拒绝。n 的实际界是 1..31，distinct class 至多 16。样本行数与不同类别数不是同一个限制。

这个严格数值形状不证明向量来自实际 Core observation；该来源仍要由 Worker 的 live join/current Replay 链维持。数值编码丢掉的返回文本内容也不会因为增加 solver 或 Cell 数而回来。

## 3. 证书与成本

在既有 parent/target/ridge 界下，|R|<2^34、D<2^44，因此这些整数转 f64 精确。后续 division 与求和仍有浮点误差；最终候选必须经原完整统计和整数 gap certificate 接受，不能从该整数转换事实推出解严格精确。

Root 还核对了两条同类行、L=1 的边界：原 Dual 的核条件数 1+4Q 超过旧门，新 proposer 的量化候选有原证书 gap 2^-25。2^-24 接受、2^-26 拒绝是不同且有理由的目标；它没有篡改旧 condition 门，也没有给新算法伪造一个旧 condition 数。

新 proposal 的保守计数是 13C+3 个乘积、7C+3 个除法、64n 个 feature 检查，C=min(n,16)。proposal 数值数组界 5,672 B，原证书阶段界 150,840+192n B；两个阶段按实际作用域取最大值。它们是定义明确的逻辑 payload/操作计数，排除了 caller 持有的输入、容器开销等，不是 RSS、FLOP、实际收费或 wall-time。

原完整统计仍有 4,420n 个乘积，证书有 13,065 个乘积及 195 个 bound squares。因而不能把 proposal 减少的比例称为端到端训练加速比。n=1 时新 proposal 数值数组界也不比旧 Dual 小。实际收益必须等同一来源、同一质量门、包含统计/证书/retention/落盘/通信的有限实验。

## 4. 后继资格与独立复核

五个测试定义覆盖非零父参数、共享 bias、完整参数末次量化、冻结辅助行、原证书边界、非法域/row/encoder、各预算不足及原参数限制。源码没有执行，测试结果保持 NOT_RUN。

Cell 独立 reviewer 完整读取相同增量与原依赖，单独重生补丁、核对 12 个依赖身份并重算公式/成本，未发现确定静态阻断。其全文 `856d76cbd6da73673cf4cd34d61bd643ce40cc8b1a150b363383712ea4cc6679` 与 JSON `fc39f0c385871f9a529b597ef5ea6c237fd57e4938a9e819661df15ff48e7fe9` 不替代原生门。

当前 Source UNKNOWN 的进程事实、Cargo/Bazel 门和运行中代码身份没有因这两份源码审查改变。此层只关闭了有限 proposer 的源码/推导问题，没有关闭真实训练权限、持久化 Candidate、迁移采用、任务效用或 foundation 学习能力。
