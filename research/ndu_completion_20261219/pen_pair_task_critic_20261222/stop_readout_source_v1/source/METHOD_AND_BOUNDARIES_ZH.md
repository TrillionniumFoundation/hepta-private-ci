# 固定停止时刻读出与逐输出风险 critic

## 已冻结的接口

原 PEN 参数和神经状态转移不改。新 decoder 的三个版本分别对应 stop4、stop6、stop8。每个版本的输入都是 **原 F32(sum/8) 接原 last，48 维**；分母不改成 k。除以八先在 F64 中精确做二进制缩放，再一次 F32 舍入，包含 subnormal ties。输出是十个 F64 score，按最低类索引 argmax；不把它说成原 F32 FMA logits 的字级等价转换。

HEADS.bin 为 14,168 B：PNPSH001 八字节；模型、data、合同各 32-byte SHA；随后三个 block，每块 mean48、scale48、10×49 weights，均 little-endian F64。RISK.bin 为 17,104 B：PNPSR001；模型、data、HEADS、合同各 32-byte SHA；随后 mean192、scale192、9×193 weights。解码严格检查完整长度、finite、scale、所有绑定，无默认头或饱和替代。

推断显式使用逐坐标 F64 multiplication 然后 addition，不调用 BLAS 推断，也不融合 FMA。训练本身使用固定 NumPy/BLAS normal-equation solve，保存实际 runtime/loaded maps/settings 和残差；不能把 F64 提案当精确实数最优。新的 native loader/Emit/HIA 尚未运行。本包只在原已付费保存状态上计算新头。

## 原数据与独立归档检查

这是 PenDigits 16 坐标／8 点模型，不是 USPS。模型 SHA 为 2efca33c1270f0f38ca8489db93dbc4ca3326111a48700a3014efe792dcc4f74。原选择固定 1,024 fit digits、256 calibration digits、512 exposed-test digits，即 512/128/256 对。真实 LABELS.json 为 5,435 B，SHA 4a19ff6b2399afd865ac4f300840012f49933b213271ff4d171e6fd92817b687；八行预测 fixture 不作标签。

本轮独立解码完整 3,269,518 B gzip，验证 CRC32、19,599,360 B tar SHA 和全部 40 个普通成员 pin。另读完整 1,280 teacher 行：三个停止时刻共有 184,320 个 sum/last F32 原字；fit 部分 147,456 字。原 3,840 session、23,040 point、3,840 paid old head 和 15 维 work 逐项核同，0 新模型/fit/exp/新头预测。

归档本身不含 LABELS 或 INFERENCE，二者从原 data-only 正常发表件另核。原 Root 文件中尚未独立解压的历史字段不改；本轮证据另立。实际 H 直接读 INPUTS 的固定 37 件 native 原件，不再次解压归档，不在缺失时自动恢复或改路径。

## 一次训练与冻结

原 fit 前 256 对（512 digits）训练三个头；后 256 对只训练 critic。此划分在任何新拟合结果之前冻结。每个 stop 头只用前段自己特征的均值/总体标准差（下限 1e-6），固定 lambda=1，48 slope 加惩罚、截距不罚，10 one-hot 标签目标。每头一次 49×49、10 RHS 解算，无正则或 checkpoint 搜索。

HEADS 写出、fsync、全文读回后永久冻结。后段 512 digits 用该同一组头产生最终类别，继而构造 256 pair 的九个 critic 目标：每个动作的 joint moment、left error、right error。critic 只看原 common4/4 的 192 个 F32 字，标准化仅来自后段；一次 193×193、9 RHS ridge。Joint moment 复用原 FIT 保存的 1、exp(-5/2)、exp(-5) F64 字，零新 exp。不会再全 fit 重训，也不会用 cross-fit 不同头的风险冒充最终头风险。

精确 ridge 严格凸：对非零 (w,b)，sum_i(z_i·w+b)^2+||w||²>0。实际解是 F64，保存有限残差但不宣布精确最优。经验风险不是置信上界，192 维观测未证明一般 Markov 充分性。已曝光 cal/test 与 pretrained 模型历史仍保留。

## 单一 controller 和原质量门

每动作 moment 估计裁到原 F64 [exp(-5),1]，两风险估计裁到 [0,1]。保留两风险分别 <= 新头动作2估计风险的动作，取最小估计 moment，平局低索引。动作2估计上自可行；这不证明真实错误安全。

候选只有一个。所有 heads/risk/FIT 在校准前冻结。校准128对只采纳或拒绝该候选，参考仍是 **原旧头、原冻结静态动作2**。三个新头静态菜单仅诊断，不能在失败时替代。严格沿用同一 mu=(511/512)uniform+(1/512)delta_i，合并相同指数参数的带符号系数，再用原 exp160 外包；要求所有 moment 上端 <0，两个错误 support <=0。

通过后 create-only 固定 SELECTION，再读 test256；失败读取0个 test shard。Test 已曝光，仅作冻结候选诊断，不得调训、阈值搜索或推广独立泛化。原 H1/QUALITY=false 不变；新的执行成功与新质量成功分开。父代理刚报告旧16目录无校准通过，本包不据此改任何规则或划分，完整实际仍由Root核收。

## 完整费用与真实接入边界

原15维 point/旧 paid head 全保留。新每对两个头另付48 F32除法、96 F32→F64、96减法/除法、960 F64乘法/加法、18类别比较。新critic每对转换/减法/除法各192、乘法/加法各1728，另计控制比较槽。新 artifacts 共31,272 B；加载频率、物理价格、wall/峰值和实际 native 新头验证 null。不能删原head、免费clone/restore、把独立 teacher 三条路径说成一次物理续行。

完整 saved 分支3,840次新头预测、384次risk预测；三头+critic四次实际候选解算。Normal-equation逻辑dot terms预留14,420,992，残差另407,271。12资格另一个2-row小解算，非候选fit。NumPy reductions、JSON、I/O、复制与调度不是零成本，也不把此账当全部物理费用通过。

## 资格与失败

12固定合成例覆盖 sum/8、subnormal、非finite/错误word、三头/平局/非零运算、完整artifact、九目标顺序、逐输出筛选、独立selector参考、小ridge、错误head、校准冻结边界、joint gain仍因右错误失败。15预定拒绝、1个合成solve；不读真实数据。

唯一入口沿原Reader/NumPy Epoch/create-only writer，所有源与实际visited输入首末核；只复核已经完整读取的输入。每个输出写前预约、fsync、全字节读回。首错和部分训练/头输出/调用账保存；不覆盖、不重试、不扩预算。新H600/work480/final540秒与512MiB是有限提议，未经实测保证充足。所有新训练、资格、收益和native结果仍null。
