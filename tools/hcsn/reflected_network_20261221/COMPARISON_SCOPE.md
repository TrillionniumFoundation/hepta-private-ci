# 反射网络 pilot：训练证据与下一次公平对照的范围

本复核只读取保存结果、梯度、参数文件和冻结实现，未重跑模型、求解器或训练，未改原始结果。
证据根：`/workspace/scratch/da8d4b2df479/audit/reflected_network_v1/execution/`。

## 1. 这次真实完成了什么

完整的新反射网络已经通过数值梯度资格，并完成一次固定终点的全166参数微调。
训练与已暴露 development 的平均 CE 均下降；development 正确数净增3。
这关闭了“只有 fields/law、没有完整可训练 coupled network”的实现缺口；没有关闭独立泛化或训练提速问题。【E1–E3】

| 保存指标 | 初始 | 固定24次更新后 | 解释 |
|---|---:|---:|---|
| Fit CE，256例 | 0.8309671709835369 | 0.8280917655270145 | 下降0.002875405457 |
| Fit正确数 | 195 | 194 | CE改善不等于准确率改善 |
| Development CE，1495例 | 0.8831609065662771 | 0.8798503950820749 | 下降0.003310511484 |
| Development正确数 | 1135 | 1138 | 准确率75.919732%→76.120401%，约+0.200669个百分点 |

逐行重算四份预测CSV的CE，最大与保存值差为 `1.78e-15`。
Fit有2例预测变化：1例对→错、1例错→错。
Development有26例变化：11例错→对、8例对→错、7例错→错；净增3不是“只有3例受到影响”。【E3】

逐条核算 `theta_next=theta_previous-0.01*saved_mean_gradient`：24×166=3,984个坐标与保存checkpoint逐位一致。
最终文件等于第24个更新文件，76个body和90个head坐标均改变；两部分更新L2分别约0.0249025、0.00790353。
参数变化与更新范数不能证明哪一部分造成质量改善；这里没有独立重算训练梯度。【E4】

训练使用 `i=(37*(32*update+j)+17)%1000`，得到768个不同fit样本，各使用一次。
256例fit评估面板正是其中前256例；它不是额外验证集。
1495例development已在研究中多次暴露，且本轮评估初始和最终各一次；固定终点保留，没有据development挑checkpoint。
初始化来自已训练吸收模型的显式166数值转移，因此这是新profile上的warm-start微调，不是从零预训练。【E2、E4】

## 2. 成本与旧实验为何不能直接排位

训练计时 `3.42874276 s` 包含batch读取、768次retained forward/VJP、61,440个反向时步、更新和checkpoint/trace写出。
Native全流程至summary写前为 `15.569076429 s`；外层pilot进程wall为 `15.642069469 s`。
这些计时互相包含，不能相加。另有3,502次评估forward；资格、编译及归档成本也不能充作零或混进训练内核时间。【E1、E2】

旧v2“matched32”只更新吸收profile的upper32，head与其余参数冻结；其24×32来自同256面板循环3遍。
本轮更换反射profile并放开全部166参数，训练样本是768个不同样本。
即使两者都写“24×32、SGD 0.01”，profile、参数支持和数据重用方式仍不同，不能形成严格质量或速度基线。
新计时也不能与v4含进程启动、父方向继承和候选选择的16.409秒直接相除。【E2、E5、E6】

v4曾在旧profile上以纯新forward反馈反向选择既有effective32方向：fit CE下降0.00016551且正确数不降，
但development CE上升0.00042313、正确数1135→1133。它是那条结构化编辑链的负泛化观察，不是对所有WSP/权重编辑的否定。
本轮BP的正development观察既不能抹掉该负结果，也不能证明反射或BP本身单独胜出。
v4继承的目标含解析输出CE误差；“无body BP”不等于没有输出导数或全局任务反馈。【E6】

## 3. Blocker状态

| 状态 | 关闭或未关闭的具体事项 | 证据边界 |
|---|---|---|
| 已闭合：实现 | 新fields→同旧帧coupling→反射law→mean/final readout→全166更新已连通 | 不再仅是独立算子/线性head实验。【E1、E2】 |
| 已闭合：所测导数 | 全网络750项FD比较0失败，最大scaled误差5.418e-9；局部134项0失败，最大4.584e-10 | 涵盖所声明参数/输入、B3、相位、反射/FIFO与端点资格；不是全域解析误差界。【E7】 |
| 已闭合：所测概率管线 | 本轮训练/评估最大质量误差约3.33e-15；新profile反射不永久丢失top质量 | 有固定profile、固定物理参数和所测轨迹的范围；不能外推任意耦合训练的梯度稳定性。【E1、E7】 |
| 已闭合：短程学习可执行性 | 真实梯度使body/head全部更新，fit和development CE均改善 | 只证明这次固定warm-start pilot；fit准确率还下降1例。【E1、E3、E4】 |
| 未闭合：归因 | 反射、head更新、lower/body更新、数据覆盖各贡献多少 | 需要同profile/支持/数据的消融，不能用更新范数归因。 |
| 未闭合：无body-BP训练 | 结构化直接编辑的自由rollout下降、持续学习与全166信用分配 | 旧direct仅覆盖upper32；反射不会自动把回归残差变成任务下降。 |
| 未闭合：泛化与规模 | 独立测试、多种初值、从零学习、长序列及多模态任务 | development已暴露，单次+3正确不能承担这些结论。【E2】 |
| 未闭合：优势 | 等最终质量的训练时间、内存、能耗、Transformer/SNN/SSM基线、HIA收益 | 本轮无对应执行；物理常数也没有学习。【E2】 |

## 4. 最有信息量的下一次：先隔离upper32方向构造

建议下一份独立协议固定在**同一个反射profile、同一个显式initializer、同一upper32有效系数空间**。
冻结其余134参数，尤其冻结head，直接测表示编辑是否有用；本次full166结果不能充当这次BP臂。
这会检验现有direct方法真正覆盖的能力，仍不能据此宣布全166无BP训练完成。

| 控制项 | 建议执行前固定的定义 |
|---|---|
| 参数坐标 | 两臂都用 `c=(bias,self,cross4,positive Call/Risk gains)`，4×8；BP由raw VJP按链式法则转换到同effective坐标，不混用raw/effective度量。 |
| 初态与数据 | 同一初始166数组；固定24×32、同768个索引及顺序，T=80；两臂均从原初值出发，不接本次已微调终点。 |
| BP方向 | 当前batch的mean CE梯度，`D_BP=-0.01*grad_c`。 |
| Direct方向 | 当前batch的输出误差 `e_y-softmax(logits)`、固定head ridge目标、整向量feature cap .02、单例统一reachable缩放；用新反射forced law与phase反解drive，ridge/正gain约束解出32系数。`lambda_f=lambda_drive=1`；不调用body VJP/JVP。 |
| 公共更新外壳 | 两臂proposal均整体缩放到 `||D||_inf<=.01`；共同固定探针 `tau in {-1,-.5,-.25,-.125,1,.5,.25,.125}`。非法gain直接拒绝，不clip；真实free batch CE降>1e-10且correct不降者择最低CE，固定tie规则，否则不更新。 |
| 查询预算 | 每轮一次当前batch forward，加至多八次候选batch forward；每臂最多6,912个训练样本级任务forward查询。同768个独立标签之外，必须单列实际重复查询、forced law、phase、ridge和反向成本。失败未消费预算不虚构为已消费。 |
| 终点评估 | 固定第24轮终点；共同fit面板和全部development，不按development选择任何scale、超参或模型；报告每例配对差异。未来独立测试需在方法冻结后单独安排。 |
| 成本 | 同实际主机/编译/线程配置，测完整方向生成、所有候选、接受/拒绝、写出和最终评估；共享/继承成本单列。主表同时给质量、实际查询和wall/CPU，而非只比VJP内核。 |

以上是**共享搜索外壳下的方向构造对照**，已经不同于本轮plain SGD。
共同八点搜索不能被拿来人为代表最高效BP：应另列同32参数、同初值/索引的无搜索plain BP作为实际使用成本参照，
明确其查询预算不同，不把它混入等查询主表。先看方向/质量，再讨论可实现的time-to-quality优势。
若BP臂复用当前全166 VJP再取32坐标，仍会计算冻结坐标和输入的导数；须明确这是参考实现，不能当作优化upper32 BP的时间下界。
第一轮两臂位置相同，可在Direct方向已冻结后，用BP臂已计算的梯度记录 `grad_c^T D_direct`，无需新VJP；
该数仅作诊断，不传回Direct选择。后续轨迹分开，不能错用另一条轨迹的梯度解释Direct。

### 一个可证明的局部改动：回归锚取当前系数

新Direct臂应明确把ridge anchor从历史raw改成当前 `c_t`；这是基于已见结果的后续算法，不冒称原v3协议。
在理想解析模型的精确算术、正gain约束当前可行、目标feature改变量为零时，forced轨迹等于当前自由轨迹，逆drive满足 `y=X*c_t`。
令 `S` 为预先规定的正对角列尺度，`Z=X*S^-1`，`gamma=S*c`。
带正ridge的目标 `||Z*gamma-y||²/M + lambda*||gamma-S*c_t||²` 在 `gamma=S*c_t` 取零且严格凸，
因此唯一解就是当前系数，编辑为零。固定历史raw锚在 `c_t!=c_raw` 时没有此一致性保证。
这消除了“零目标仍被锚拉回”的偏置；**不证明非零目标的真实任务损失下降**。
固定头的目标CE下降界、轨迹可达性和自由网络的CE下降仍是三个不同命题，最后一个仍须由共同free rollout验收。

## 5. 保存证据索引

【E1】`pilot/SUMMARY.tsv`，SHA256 `8ffca203e14dce09a36bbe950607f76b0f54ebdc430680cdc83076135b2e3bc6`；`EXECUTION.json`保存外层时间。

【E2】冻结的 [`EXECUTION_PROTOCOL.json`](EXECUTION_PROTOCOL.json)、`execution/tools/hcsn/reflected_network_20261221/pilot.rs` 与 `fixtures/SOURCE.json`。
Initializer SHA256为 `a009c7ad20d62c2f179f429fa87ac59add1a40bd5bfb8432aa4a48a2d186e0e9`。

【E3】`pilot/{INITIAL,FINAL}_{FIT,DEVELOPMENT}.csv`；本复核仅重算保存logits的CE、标签/预测变化。
Final development CSV SHA256 `fd23a8d717141817154c6ca58119be3a6bd2b57101f3676eb61057c4980a00a0`。

【E4】`pilot/GRADIENTS.csv`、`INITIAL.parameters.f64le`、24个`UPDATE_*.parameters.f64le`及`FINAL.parameters.f64le`。
Final SHA256 `9da3385fe342ebc6f7a07ce10cc47df1bc47a55530537ee830ccd6e68a11b754`。

【E5】旧 [`baseline_reverse.rs`](../inverse_force_20261221/baseline_reverse.rs) 与其 [`PROTOCOL.json`](../inverse_force_20261221/PROTOCOL.json)：upper32、面板取模256、三次循环。

【E6】已保存的 [`v4 RESULT_REPORT.md`](../feedback_edit_20261221/RESULT_REPORT.md)，包括父成本、实际负development结果与选择规则。

【E7】`qualification/SUMMARY.tsv`、`local_checks_summary.json`、`CHECKS.csv`及`local_checks.csv`；本次只读其保存结果，未重做资格。
