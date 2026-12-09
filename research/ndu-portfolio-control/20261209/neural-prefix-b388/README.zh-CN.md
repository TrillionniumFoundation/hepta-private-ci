# 真实 Hepta 神经前缀树：递归 NDU 资格研究

本版本把已独立审查的 `nested_value.py` 接到真实 Hepta sampled generator。它解决的是“完整神经状态、信息揭示顺序、条件估值和实际输出是否接在同一条可核验路径上”，不训练参数，不选择最优 policy，也不证明未知输入泛化。

## 固定目标和时间顺序

模型仅接收原始数据协议中的七个公开输入字段。每个 mask 取一个事先登记的输入，执行三次 shared core 转移，随后 STOP 和实际四模态交付。每次转移继承并克隆完整状态，包含公开值、context、shared、四个 slot、core voltage/event/adaptation、feedback、时钟、freshness 和 revision 元数据；不能只复制神经隐向量。

每层分别生成 8、4、4 个条件后继。最后一层创新同时包含第三次 core 转移和完整发射。每个 mask 有 128 个叶、168 条实际 core 边和 41 个内部节点。父状态在所有 child 执行前后保持相同摘要。克隆会 detach 计算图，资格研究不做梯度计算；其数值语义另由原始完整路径的逐 packet 完全相等门验证。

三个 mask 是 1、8、15。每个 mask 另执行一次原始 `complete_path_with_factors`，重用树中 `(0,0,0)` 路径的创新，比较 encoder、三次 core 的完整前后状态/辅助量/RNG、STOP、decoder、raw emission、解码数组和真实媒体摘要。该回放属于三条额外实际路径，不是额外独立统计样本。

## 终值与真正的条件递归

固定联合核记为 k，真实交付为 Y，外部条件目标为 Q。终端偏好是

\[
G(Y,T)=1+k(Y,T),\qquad
W_3(Y)=\sum_{T\in\operatorname{supp}(Q)}\frac{Q(T)}{1+k(Y,T)}.
\]

因此 `1/2 <= W_3 <= 1`。这里完整积分的是私有终值目标，目标不会被揭示给生成器。它与 `1/(1+E_Q[k])` 不同，也不将平均 decoder 输出或平均隐状态代入非线性偏好。

固定每期收入为 `1/16`，beta 为 1，递推

\[
W_d(h)=f_d\!\left(\mathbb E[W_{d+1}(H')\mid H=h]\right),
\qquad f_d(z)=\frac{z}{c_dz+\beta_d},\qquad U_0=1/W_0.
\]

正收入是本次资格的显式偏好 profile；它不证明继续计算本身应获奖励，也不解决一般 endogenous stopping 的空转激励。未来 policy/收入/时钟改变需要另行登记。

每个叶的核值使用原 `pair_record` 在实际 PNG/APNG/PCM/text 数组上给出向外有理区间。由于倒数单调递减，分别使用 `1/(1+k_upper)` 和 `1/(1+k_lower)`，完整目标质量精确为 1。最后将两个端点向外取整到 `2^-64`；每端点新增误差小于等于 `2^-64`。保存每个目标 pair 的原核区间和 CPU 比较门；不会把浮点 CPU 值冒充严格数学值。

## 共享前缀的统计处理

128 个叶不独立。首层八个完整 subtree 在理想独立创新模型下独立；同 subtree 的叶共享早期创新。不能用 128 当作 IID 样本量，也不能直接套用独立粒子的普通 MMD U 统计。

本研究使用原封版 reader 的条件节点 Hoeffding 区间、全树 bounded-differences 区间及显式嵌套 Jensen 向下偏差上界。每个树分配 alpha=`1/60`，三树的 union 预算为 `1/20`。有限分支的 nested plug-in 点估计不是 population NDU 的无偏估计。宽置信区间仍是应报告的结果，不因此追加有利样本或替换输入。

数学区间依赖三个不能仅凭回执字符串证明的执行假设：完整状态适配器真实、基础创新理想独立、原始转移是 total bounded law。唯一 seed 地址和全局 RNG 不变可检查实际流的所有权，但不能证明 PRNG 的理想概率性质。完整有限运行也不能证明所有未观察创新都不会触发原数值拒绝。因此结果字段明确写为条件资格，不写成无条件全域证书。

## 原目标读取门保持原样

所有 128 个叶和额外原路径回放完成后，才调用原 `LearningTargetTable.full_targets` 对这个 case 解码目标和执行估值。其四条独立学生交付要求由固定的 `(0,0,0)`、`(1,0,0)`、`(2,0,0)`、`(3,0,0)` 四个叶满足；它们来自不同首层 subtree，选择与输出无关。没有放宽原目标读取 guard。

数据准入会在计算前逐字节核验所有 3,571 个原文件，包括目标文件和 posterior；这是完整原证据绑定，不能称作 OS 级目标访问隔离。应用接口约束是目标不传给 model/actor/创新地址，case 的目标解码与评分在学生交付之后。

## 计费、失败和结果身份

完整登记合计 387 个四模态输出、513 次 core 转移、1,548 个媒体文件、6 次 encoder，0 次 optimizer，0 次显式 backward。每个叶的虚拟单路径都合法花费 185/190 credits。研究树只为实际执行的前缀计费一次：

\[
6\cdot10+513\cdot40+387\cdot(5+50)=41865.
\]

把 387 个输出都当作独立执行完整路径的参考值是 71,595；这两种数不能混用。实际墙钟/CPU 单独记录，本实验不建立真实硬截止时间或生产 batching 加速保证。

任何数值、身份、IO、codec、统计读取或原路径 parity 失败都停止本研究并保留原前缀、最后已尝试操作、模型、梯度、原异常及清单。失败不被替换成低分输出，部分树不生成完整 NDU 证书。本版没有采用另行提出的 absorbing-failure 扩展。

执行前必须通过同一运行环境的完整 numerical-v5 CV 资格，校验四份原回执、全部源文件和原祖先。只有源/协议/人口封版并完成独立适配器审查后才可启动。

```bash
python run.py --source /absolute/original-v5-source \
  --ancestors /absolute/original-ancestors --data /absolute/original-data \
  --qualification /absolute/same-runtime-v5-qualification \
  --output /absolute/new-prefix-result
```

`RESULTS.json` 是全部登记人口完成的标志；`FAILED.json` 是原失败，不是可自动续算的完整结果。原始状态、媒体和完整模型证据保留在被授权的私有运行环境，公开报告只发布不会暴露私有权重的证明、源身份和小结果回执。
