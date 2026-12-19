# Root text margin proposal：独立源码与数学对应审阅
状态：在以下明确范围内未发现静态阻断；未执行候选、求解器、模型、AST、H 或 Git ref 修改。
## 固定原件
model：d04a0e3519fa555361b0de2bdd6708120834cbaa，411 LF 行／20,923 B，SHA256 450af08b37d17e549eb8bdf9c40dda55bf58ad1727e1f519eb873aa461823147。
worker：f68d986eab4690f0190275914694321b2f8c6361，510 LF 行／27,500 B，SHA256 2889dc819b72d1aaf78a3ae03e6796d5d507bd93de391140b7e0dad4aa8bc2bf。
模型前像 91620b4daa31f7d36a7846b03a01f93424516f66；worker 前像 0060823f7dfd25f9e9af89a942f0e983f0ba6d45。
精确差分 b81ee660244b7be2471c572fc82c2f7443dfbff0／54435f378ea585431a77218b031dec54afe81128，5＋8 替换逐个唯一，正向及逆向逐字恢复。
旧 codec 1e6ede5207f0a41ab642e5d551460e025e1b5f97、tree a7a224d1490d709f61f760cd1213bbcb05403793 的实际 UTF8/menu/73 路径及评价接口已结合复读。
新数学稿 837ef47db7810e74571ea3d55f6ab50ea3945012 包含本审阅推导，数学独立 peer 另交；本文不冒领自己稿件的独立审阅。
## 真实数据流与约束
完整读上述 411＋510 行；原 NeuralMedia class、typed16 初值、policy/advance/head、参数布局及原 soft surrogate 保持原字。
propose 仍先算原全参数 soft 梯度一步、F32 更新与盒裁剪，再调用修正；没有用 text-only 修正代替共享／数值提案。
实际八个 train ID 与旧 bank 顺序一致，长度 10,14,13,9,24,21,13,11，123 个含 EOS 槽、25 个位置；不读取 eval 选择候选。
每槽以冻结 post-soft h 加 bias 1 构造 Z，F64 gelsd/rcond=2^-40，目标类 2γ、其余全部 256 类 0，γ=2^-8。
这给更强等式的最小范数候选；有限精度输出、rank 报告或 residual 不能单独证明真实秩、原 margin 不等式 QP 最小值或盒／半径可行。
所有 25 槽先写临时张量；源码完整返回的 rank 或 finite-solution 拒绝只返回原 soft candidate，没有逐槽安装。
全部临时 F32 参数须有限且在 [-4,4]；不再次 clamp；尾槽保留原值。全部 109225 个变动槽系数用精确整数平方和核合并 R=8。
R=8 是新附加 text 编辑半径，并非原 STEP=1/8 或旧到新全参数半径。原 soft 参数未另存完整 checkpoint，元数据已明确外部无法仅由最终 checkpoint 重算该半径。
F32 转换的 exponent=0／normal／255 分支正确；整数单位 2^-149，margin 阈值 2^141，R² 阈值 2^304；盒内总平方和严格小于 2^321，JSON 采用十进制字符串。
## 真正输出与事务边界
通过盒／半径后才 deepcopy soft candidate 为 trial，copy 两个 head0 参数；非 text 参数逐项相等，八个 initial 再采样相等，原 candidate 不被部分修改。
text_probe 对整个 64×257 F32 head 先核 finite；按原目标前缀合法集合遍历 22009 个竞争约束，并用原 target-free codec 实际生成／decode。
margin 整数差和完整 payload==target 同时通过才返回 trial；未把目标或教师前缀传给实际 actor／decoder。
整数差直接比较实际 F32 logit words，不依赖未证明的 TF.linear 累加误差界。8 个完整根目标的保证包括每个目标 byte 和 EOS，不是仅首 token／EOS 对手。
正常 rank/finite/box/radius/margin 拒绝保原 soft；lstsq 异常、非有限 residual、共同截止等异常直接进入原 worker 外层错误保存并终止。
这些异常不被说成零费用，也不冒称一定有完整 repair 返回记录。已完成诊断计数不重建 in-flight 部分工作。
## 原接受门与有限树结论
worker 仍保存每轮完整最终 proposal 后评价一次原完整树；仍为原 CE 严格门与四个 exact μ 严格增益的交集，joint_ungated 继续按旧定义提交并保存门结果。
修改前后不新增完整树评价：224 树／17 checkpoints／四臂各四轮；原 evaluator、Q32 补偿、固定 μ 和根费用没有借 margin 更改。
8 根全部生成目标时，保根 text 的规范路径为 1＋6＋36=43／73，每 context text 质量为 1；其余质量非负给固定 μ 下界 43／73。
这只在旧 text μ 确为 0 或低于所给下界时直接推出 text 严格改善；未来非零旧均值不能沿用首轮结论。
相对 post-soft 点，纯 head0 修正只能改变每 numeric 模态的 4／73 路径；static 臂忽略反馈，三 numeric μ 不变。
static 的 soft text μ=0、其余三 soft 增益为正、全路径完成时，真实 CE 对 soft 点不降；相对 old 的四质量严格改善另需 old text μ<43/73。仍由原严格区间门验收，未预填成功。
根保证不覆盖 ±1／feedback 锚、全树任意状态、eval、自然总体、全参数全局最优或部署共同 profile。
## 计数、出版与未闭合事项
每个完整返回 proposal 恰 25 次 solve；initial/head/decode 各为 8 或 16；16 proposal 恰 400 solve，三种额外调用各≤256。
worker 要求的 schema/123/22009/25/8或16 字段与模型返回逐项相容；原 17024 仍仅为完整树实际发射数，新增 probe 单独记账。
surrogate 内部 head 计算并非实际 bytes 发射，另有原有 graph 范围；本审阅未把所有神经算子合成 17024 的错误上界。
新记录保存 root/head hashes、payload hex/SHA、全槽最小精确 margin；没有保存全部 h/logits 原 words，hash 不等于可独立重算最大竞争者的原件。
同样未保存完整 soft θ_s、全部梯度或内部 scratch；独立复核完整数值求解需另有实际原件，不能由这份静审补足。
proposal cap 32768、decision 16384、verification 262144 原字不变；超限仍原失败出口。本审阅只核 source 字段，完整容量／parent 生命周期由另一独立 peer 接续。
model/worker 分别 20923／27500 B，均在原每源 65536 门内。新增线性代数／整数验证有工作量，不保证原时间／内存窗口一定完成。
未检查尚未送到本审的最终 parent/PROCESS/CREATE 新身份，不用这份 model peer 代替 ROOT 的实际资源和来源准入。
以上结论来自原字源码、有限计数手推及纯文本／hash 核，没有执行候选、导入模型、运行 oracle、采样、科学 forward、H mutation 或 ref 更新。
