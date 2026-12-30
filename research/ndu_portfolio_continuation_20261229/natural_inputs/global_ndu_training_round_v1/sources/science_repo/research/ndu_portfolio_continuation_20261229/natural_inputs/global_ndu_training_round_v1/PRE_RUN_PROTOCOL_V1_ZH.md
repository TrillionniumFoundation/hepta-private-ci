# 全局NDU真实训练轮次 V1：执行前固定协议

SOURCE_ONLY。本文固定科学设计；未知数据身份或未审执行包不由本文授权。根实现训练，natural_inputs写数据准备源，runtime_compute唯一执行准备/科学/Git。

## 1. 数据与四组

每模态train/validation/test各64例。Fashion各原split取rows0..63。FSDD train取0..15、64..79、128..143、192..207，即四位原训练说话人各16条；validation/test各原64全量。保持原顺序，不使用标签作输入、分层选择或调参。

Fashion subset ZIP1148663B、SHAdb5c13d3e8b857dce0afca031f3d981497070391b4dc88077aabc9f363189a84；FSDD ZIP1944999B、SHAa3b4cd020fba3a776e2a5ade622128e0dfabc9312881ffc92e2892cb4418cbf9。原step100权重/config及原像素/PCM前缀不变。纯准备器生成9个raw+原4权重/config+INPUT_MANIFEST，共14件；单件≤4MiB，总含manifest≤8MiB，实际SHA由准备确定。

归一化沿原float32(u8)/255和float32(s16le)/32768，再cast FP64；有效长度和零padding保持。目标是原内容重建。它是外生task-mixture，非共同语义配对。validation/test仅在初态/最终态评价，不选步长、更新数、checkpoint或种子。原数据曾在项目出现，标注development heldout，不称pristine confirmation。

固定组顺序：original_mean、original_ndu、context_mean、context_ndu。每组一对原I/S模型；C加既有ContextHead/ContextStream，种子I3301、S3302。相同架构两个目标的初态逐字一致。原四个无效终层gate/out参数保持非活动。CPU FP64、eval、无线性外随机层或数据增强；原decode中的2*latent−1、sigmoid/tanh和有效长度合同保留。原活动Tensor每模态18，C20；活动参数I66480/S282912、C-I95184/C-S348480。

每组训练law固定I64随后S64、p=1/128，Δ1、ρ.02、λ.005、bound4、rate_bound.02、r0；mean β0，ndu β.1。I的Y=-.25-MSE，S的Y=-.25-.5*MSE；S逐例只用有效PCM。所有组另统一用β.1评价。

## 2. 更新与停止

每组最多6轮。每轮首遍no_grad，按模态各8个B8块得到完整128个Y；统一一次root与cotangent backward。第二遍保持同一参数、输入、RNG代际，同批布局重放16块，每块一次真实模型backward，累加全局α加权梯度；每块Y必须逐字一致。

按METHOD_AND_PROOFS_V1_ZH.md取g_F=D*g_U、R=max(1,L2θ)、d=R*g/max(L2g,1e-8)。固定η_j=2^(-6-j)，j0..5、σ1e-4、F增益裕量8e-12。每个候选从同一原θ构造并实际评价完整128训练任务，首个通过者接受；拒绝后恢复原θ。

零方向或六候选耗尽，停止该组并保留原θ与全部记录。不扩网格、不换优化器、不追加方向。其它固定组可在原deadline内继续；失败组不剔除。仅写新实验目录，原权重不可修改。

每组最终评价validation/test。最终训练指标复用最后一个实际已算且代际匹配的128读数，明确不是另一遍免费前向。保留最终权重、C head、最终留出重建Tensor、逐次fsync日志、每个拒绝及实际完成工作。检查点可原子替换本轮自己的当前状态，不能覆盖其它实验文件。

## 3. 标量容量与最小前置

新目录保留旧64容量源，显式扩为128；不改Profile、80步二分、原残差门和梯度公式。两个β分别检查16个Y_i=-.25-i/32（i0..15）与每项复制8次后的128原子law，共4root/4backward。U及聚合α相符（abs2e-12/rel2e-10）、非负质量与残差须通过。0模型调用；失败则不训练。

不重跑旧C方向资格、内容28或Initial54。

## 4. 事前最大工作量

上限按4组×6轮×每轮6候选，加初/终validation/test计算；提前接受/停止必须报告实际值。

| 项目 | 上限 |
|---|---:|
| 完整预测批，B8 | 3328 |
| 真实模型backward | 384 |
| 接受参数更新总数 | 24 |
| 完整128任务候选评价 | 144 |
| 完成stem block events | 2449408 |
| dense forward MAC | 17114333184 |
| 产生的输出Tensor字节，非保留量 | 519700480 |
| 标量root | 207 |
| 固定二分迭代 | 16560 |
| 隐式backward | 28 |

每模态每组最多52次完整64例前向：6×(首遍+重放+6候选)=48，另初/终val/test四次。原I/S每例MAC312832/925696；C-I/C-S为341504/991232；events每例I56/S128。计入实际执行的无效终层dense forward与S全部64帧。backward、非线性、版本扫描、复制、root、I/O和序列化不归入dense MAC，时间和内存另记。

207个root含4前置、24训练law、144候选、24初/终留出自身/共同profile评价、4个均值组初/终train共同profile和7基线。相同profile复用已得标量；代码如需更多调用，须执行前修订，不能事后改数。

基线用本轮train64的图像逐像素均值，搭配S静音或按有效位置估计的train均值；三个split共6个共同β.1根。另保留目标复制的零MSE上界和一个恒定Y根；它只说明重建任务的无瓶颈参照。基线有实际主机和数据成本，0NN。

## 5. 环境、失败与归档

优先正式HeptaRuntime Colab/Kaggle。2.14.1+cpu须先通过独立最小迁移资格；否则可用明确记录的原2.9.1+cpu ROG后备。最终RUN固定单一环境；科学失败后不能临时换版本重跑。不安装依赖或修改provider配置/准入。

预算：1CPU、Torch1/interop1、逐进程AS16GiB；科学活动450s、整树540s、外任务600s。请求2GiB与实际aggregate cgroup观察分开；AS不等于整树内存约束。受控subreaper确认完整树静止后才收取，不能仅看leader。

交付最多30用户文件、逐件4MiB、总量含manifest≤96MiB，另留2个平台输出位。固定组私有Tensor归档；过大ZIP仅在同任务内字节分片并验原SHA。超容量保留原件并报告交付失败，不另起job规避限制。不得把未知失败工作填0，不自动重试科学。

## 6. 结论与未闭合项

执行完整性、真实更新、训练U变化、留出质量分别报告。留出U不升、S不及静音/均值、成本高、未取得更新均保留。接受一步只闭合固定开发分布的更新链；局部上升不是全局网络最优。

同一任务的动态输出选择、真实跨模态配对、逐stage递归NDU训练、内生first-passage/reset边界梯度和完整HIA原生训练仍须后续实现。本轮结果用于决定下一改动，不能预填这些blocker已闭合。
