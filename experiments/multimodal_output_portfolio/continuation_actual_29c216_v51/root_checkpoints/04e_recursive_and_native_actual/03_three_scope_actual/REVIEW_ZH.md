# R1 三范围账目：独立保存算术复核

## 结论

本次复核通过。它从三个实际端点的原保存词和精确 Fraction 重新检查两组有限差分、费用与残差分解，没有调用原账目函数、CE、C0、模型、native、codec 或目标评分。e668 原先在同一个 current 上提出两个候选，按原 J-only 规则选择 `1/512`；这个实际选择、11826 完整独立读回 PASS 及没有外部模型采纳的状态均保持。

**方法上的关键缺口是：完整递归 J 的词值提高，没有带来多数硬生成结果的 joint 评分提高。** 对 `1/512`，18 个硬 joint 中 17 降、1 升；对 `1/8192`，18 个全降。两组各 8 个 native mean 词全部下降，但各 8 个隐式解 y 词全部上升。rho、kappa 词全部下降，精确 secant 分解中的正系数项超过负 mean 项。这是保存代数关系，没有计算固定偏好的混合端点，也没有把全 J 增益分成因果百分比。

rho/kappa 不是本轮直接可训练的自由偏好参数。它们来自冻结的状态到偏好映射；W 改变状态，也就能改变映射的有效输出。原反向链明确包含这一路。因此“映射参数冻结”不意味着“三端点系数相同”。源定位与新对照设计见后文。

## 1. 证据与独立范围

| 层次 | 固定身份 | 本次范围 |
|---|---|---|
| 原科学 producer | MF `e6681947706baf33d650bde61357c0e124d5943ef7d73b4d54c7491f32ed81a5` | 读取原 RESULT/BINDING/回执与所选保存值 |
| 原完整独立 reader | MF `11826f1bec0a91b35bf912582d3058bf46ef3a4976e23323770ab8f05c0ce0b0`；job `1a2c03cc9aa-49c7-11d76` PASS | 复用已完成 typed/完整归档资格，没有重跑 |
| 账目 R1 | MF `3a3266631405019e67824eb1ffbb0d9ba43005bacf5185f5c7e6c71f06e4074f`；job `1a2c0876071-49c7-12b60` PASS | 核完整正常请求、终态、stdout/stderr、语义回执、source 前后与账目 |
| R1 原归档 | 17,591,300 B、41 成员，SHA256 `1d22dfdb4f8a45519a4a554161f9162d0a0aecd3d8c89cb0a61a618d321863f3` | 本机没有重新读取整个原归档 |
| 本机 selected export | 402,784 B、42 成员，SHA256 `c1aed9cd8d3d1db630cb366ae7bd722acf866f06064d53938573e9fe409d1583` | 整包 SHA、全部成员 CRC/EOF/长度/SHA、manifest 独立核对 |

42 个本机成员包含原归档的 39 件、原完整 ARCHIVE_REPORT、原 RECEIPT 与运输 manifest。明确未纳入的两件是原 producer 的 8,257,771 B ARCHIVE_REPORT 和 5,171,640 B SOURCE_ORIGINALS.zip；固定 pin 保留在 manifest 中。root 先前的原档检查仍是独立证据，本次不冒认再次读取未在本机的正文。

完整 `ACCOUNTING.json` 为 1,186,941 B / SHA256 `34d3a300fc91c08e81b746999507b0531797447c03fd23106fa81d7948ff4158`。三份 literal 含 3×18 硬终端、3×8 native 标量、3×47 CE。三个 source-map 分别选取 **231、199、199** 项：current 的 71 个 callback 包含反向，两个 trial 各 39 个 forward callback。这不是重新解码全部 40,864 个 producer 归档成员。

独立 `VERIFY_SAVED_ARITHMETIC.py` 只导入标准库。binary64 从符号/指数/尾数直接解为 Fraction；十进制显示仅做 roundtrip，不参与判等。复核涵盖 94 对 CE、16 对 C0、36 对硬终端、144 对 payload descriptor、全部相关向量差和费用包装。64,184 次断言主要包括重复的词与有理数准入，不代表同样多的独立科学命题。详见 `SAVED_ARITHMETIC_REVIEW.json` 和完整三次本地复核记录。

## 2. 原有限集合选择与五列变化

current 五值依次为 J `0.74581536036703733`、H_T `0.70967383995916289`、H_I `0.98902573743243660`、H_A `0.99939183600788373`、H_V `0.98016488147210268`。表中小数仅显示精确 Fraction 的近似。

| 从同一 current 出发 | 1/512（原选择 0） | 1/8192（另一真实候选） |
|---|---:|---:|
| J 终值 | 0.74581683561641998 | 0.74581545521192061 |
| ΔJ | +1.4752493826541979e−6 | +9.4844883280487124e−8 |
| ΔH_T | 0 | 0 |
| ΔH_I | +1.0794973803740504e−9 | −1.0057198518431676e−8 |
| ΔH_A | −7.0657765860460131e−8 | −4.2226335761341716e−9 |
| ΔH_V | −4.8053688206373124e−7 | −1.2101617374860041e−8 |
| 原条件 word-dot 预测 | +1.5930075025783180e−6 | +9.9562941247270411e−8 |
| ΔJ 减原预测 | −1.1775811992412005e−7 | −4.7180579667832910e−9 |
| 保存最大 input-unit 坐标漂移 | 0.00013360241428017616 | 0.0000083507038652896881 |

两步均通过预先固定的 `1/1024` 输入门。本次重核原 8×768 维完整准入返回的整数阈值、最大值与平方和基本不等式，没有重新读取 6,144 个输入词替代 11826 的完整检查。

精确 ΔJ 分别为 `3321966285/2251799813685248` 与 `427143381/4503599627370496`。原最终 W 为 `73bf74aededdc1bd88b05837dbbefd93272947af23208ead0e9ab9a0a3b97b20`。两候选使用同一 current W、同一 fresh J bar、同一 proxy；小步并非在大步之后继续更新。原四 H 不设接受 floor，所以 H_A/H_V 下降不推翻原 J-only 接受事实，生成质量的额外主张仍未建立。

预测是已认证 F64 梯度词与实际 F32 位移的精确点积，保留原未约分 `2**1223` 尺度。96 块、393,216 项由原 11826 完整准入，本次只核完整保存返回。预测差额不能命名为纯曲率、纯 codec 或纯偏好因果份额。

## 3. 硬生成表和量化输出

| 每组 18 个终端 | 1/512：升/平/降 | 1/8192：升/平/降 |
|---|---:|---:|
| 硬 joint | 1 / 0 / 17 | 0 / 0 / 18 |
| T | 0 / 18 / 0 | 0 / 18 / 0 |
| I | 2 / 9 / 7 | 0 / 11 / 7 |
| A | 0 / 0 / 18 | 0 / 0 / 18 |
| V | 1 / 0 / 17 | 0 / 16 / 2 |

18 项是两个固定 context 各自 Stop 与八个子节点，**不是 18 个独立样本**。每项 joint 精确满足 `sum(T,I,A,V)/8 + min(T,I,A,V)/2`，有限差分也按 mean 与 minimum 两项闭合；没有重新运行质量评分。

按 T/I/A/V，改变的 payload descriptor 数分别为 `(0,9,18,18)` 和 `(0,7,18,2)`。全部 18 个文本 descriptor 在每个比较中相同。11826 已完成媒体归档验证；本次核原 descriptor 的 byte/hash 字段，不重读 selected export 中不存在的媒体正文。H_I 是事件/action/context 的归一化 CE，不是硬表简单平均；它的小升与多数 I 终端不升没有算术矛盾。

## 4. C0 保存代数：mean 下降、有效折减变弱、y 上升

把所有保存词解释为精确实数，定义

\[
E_t=\mu_t-(1+\rho_t)y_t-\kappa_t y_t^3,\quad
D=1+\rho_1+\kappa_1(y_1^2+y_1y_0+y_0^2)>0.
\]

纯多项式恒等式为

\[
D\Delta y=\Delta\mu-y_0\Delta\rho-y_0^3\Delta\kappa-\Delta E.
\]

这里是精确 `1+rho_word`，不伪称等于原 kernel 的每次 rounded 加法。差额均留在 E。**E 同时包含未直接保存的非线性惩罚和数值差额，不能单独叫 `A*tanh(z)^2`，也不等于 stored residual。** 本次不求 tanh、隐式根或任何新混合状态。

下表是四个 mode 除以 D 后各项的近似显示范围；不是机器区间界，也不能把这些项跨 mode 加成全 J 因果份额。完整 16 组精确分子/分母保存在 JSON。

| 步长 / row | mean 项 | rho 项 | kappa 项 | E 合项最大绝对值（近似） | Δy 范围 |
|---|---:|---:|---:|---:|---:|
| 1/512 / 0 | −7.861e−8 ～ −6.878e−9 | +1.767315e−6 ～ +1.767340e−6 | +2.466644e−8 ～ +2.466754e−8 | 7.638e−17 | +1.713388e−6 ～ +1.785130e−6 |
| 1/512 / 1 | −2.534203e−7 ～ −2.397173e−7 | +2.189445e−6 ～ +2.189590e−6 | +4.603002e−8 ～ +4.604030e−8 | 5.943e−16 | +1.982210e−6 ～ +1.995773e−6 |
| 1/8192 / 0 | −3.837e−9 ～ −5.167e−10 | +1.104707e−7 ～ +1.104722e−7 | +1.540626e−9 ～ +1.540695e−9 | 4.752e−17 | +1.081761e−7 ～ +1.114959e−7 |
| 1/8192 / 1 | −5.373896e−8 ～ −3.569038e−10 | +1.368528e−7 ～ +1.368619e−7 | +2.878281e−9 ～ +2.878924e−9 | 1.891e−15 | +8.600183e−8 ～ +1.393751e−7 |

所有配对的终端费、current 费、dynamic-root 费、Stop 费、critic 费完全相同；原 conversion/subtraction gap 均单独保留。账目解释了保存式中哪些项抵消了负 mean 项，没有给出“只改变 rho、其他不变”的真实反事实。

## 5. CE/log-law 与原完整 J

47 个单元中，J 的两行 action 和一个 context 使用 raw CE；四 H 各 11 个单元使用 normalized CE。独立核每个保存关系 `V=R-nZ+e` 与 `ΔV=ΔR-nΔZ+Δe`。没有重算 exp/log 来冒认重新证明原 CE 核。

两组的 context log 词完全不变。每行五个 action log 词改变；保存的 zero-return 差 row0 为 0、row1 为 `−5.5511151231257827e−17`。这是 raw CE 的诊断，没有偷偷减入冻结 J。

原 `visible_modal_critic.soft_policy` 先算归一化 `weights/weights.sum()`，再取 log；其反向是 log-softmax 链。context logs 固定两个 `−log(2)`，event logs 来自 `[1-p,p]`。源码中没有可独立调节、绕开归一化的共同 log-mass 参数。因此不能仅凭 raw CE 的名字把本批增益归为 mass 漏洞。

原 J 是包含 Stop、paid C0、固定费用和 state-dependent action policy 的递归 utility。硬表只是其输入之一。当前观察暴露的是原目标与“生成质量提升”解释之间的差距，没有证明原程序算错 J。

## 6. rho/kappa 的参数与状态链：逐项源证据

完整读取并核对 e668 manifest 的 11 份原字源在 `sources/e668/`；完整原路径、SHA256、函数行范围在 `SOURCE_ANCHORS.json`。

| 文件 / 函数 | 源码确定的关系 |
|---|---|
| `ndu_weighted_driver.py::coefficients_from_features` | 8×3 WEIGHT、BIAS、BASE、SCALE 是源码常量；raw_j 为 8 特征仿射和，系数为 BASE_j+SCALE_j*sigmoid(raw_j) |
| `ndu_weighted_driver.py::Coefficients` | rho∈[.05,.125]、kappa∈[.02,.0625]、A∈[.10,.25]；raw 若存在必须再现系数词 |
| `hcsn_weighted_adapter.py::_snapshot` | 验证完整 q.State 并保留 400 词：8 boundary、320 active、64 age、8 escape |
| `modal_native_adapter.py::forward` | 从这 400 词的前 8 个 boundary 得到 `2*(x-LOW)/SPAN-1`；同一 row 四 mode 使用同一状态偏好映射 |
| `gc_objective.py::_native_forward` | 把实际 root.state 送 adapter；每个 context 使用单行 native batch，conditioning.row 固定 0，与 outer context 编号分开 |
| `gc_forward.py::generate_row/validate_row` | 新 embedding 经原 input/initial 路径产生 root.state；common 四步保持其物理状态，paid 支路另走 16 ticks 和 ActiveStep |
| `modal_native_adapter.py::pullback` | 系数局部导数链回 8 features，再给 full_state 前 8 项 `2*bar/SPAN`，后 392 项该局部项为零 |
| `gc_reverse.py::_row_scalar/common_pullback` | 该 full_state 项加入一次，经 initial/input 回 embedding；coefficient_bars 是诊断，不重复加入 psi |
| `iw_projection.py::forward/backward` | 唯一新 Torch Parameter 是共享 W；8 个 unit 共用 W，一次实际 J VJP，无额外除 2 |
| `iw_proposal.py::prepare/propose` | 两步仅改变 W 的 F32 字节，不优化偏好常量或 utility head |
| `iw_endpoint.py::run` | 每个 W 重新生成 18 输出、72 payload seal 后释放旧目标，重新计算固定映射，再做原完整五值验收 |

因此，原 W 的条件梯度确实能通过输入→初态→boundary 改变有效折减强度。三范围的 400-state 词每行均有变化，同一 row 四 mode 的 rho/kappa/A 变化相同，符合这条源链。没有证据表明冻结偏好常量被直接改写。对于正的 y，隐式方程的局部 `dy/drho=-y/D`、`dy/dkappa=-y³/D` 为负；降低有效 rho/kappa 可提高递归值，即使条件 mean 没提高。这说明了原目标允许的路径，不等于证明该路径独自造成完整 J 增益。

## 7. 下一实验与可证明条件

`NEXT_PROFILE_DESIGN_ZH.md` 给出独立注册的 coupled-state / freeze-preference 对照，当前仅设计。原 e668、原 J、接受规则、历史 owner 和失败均不修改。固定偏好诊断须绑定 current 的实际系数三词；若用它生成候选，候选仍须经过原条件 word-dot/input-trust 门、原完整生成、原 coupled-state J-word 接受。shadow J 不替代原主目标。

条件定理：若共同值域内 C0 对 children 单调，偏好、费用及 event/action/context laws 全部固定，配对叶硬 joint 全不升，则有限递归 utility 不升。当前小步的叶下降成立，但偏好与部分 laws 变化，所以不能直接套用。固定偏好标量还可用 `Δmu+A*z0²<0` 作为 RHS 严格下降的充分条件；来自 `tanh²(z1)≥0`、`tanh²(z0)≤z0²`。本次仅给条件，没有计算新的反事实根或其机器词结论。

## 8. 失败保全、复核开发与发布范围

`history/` 保留原 a0f81 job `1a2c05e407b-49c7-12467` 的完整 FAIL 原件与原源码 ZIP/MF。原错误是把原 word-dot 未约分固定尺度整数对误当成必须已约分的 descriptor。R1 仅修该 ABI，保留原数值、正分母 `2**1223`、严格计数和全部代数门。

本独立脚本开发时另有两次本地关系检查失败，已完整保留：先误把 native batch row 当 outer context row；再误把 current 的 231 项当作三个 scope 都 231。核回冻结 `iwx_extract.py` 后固定为原 `row=0`、`231/199/199`，没有删除门或改变 actual。第三次完整通过。这是保存元数据/有理算术复核开发记录，不是三个科学实验。

本报告不证明完整网络实数梯度、全 IEEE/native/libm 误差界、总体质量或泛化改善。旧 HOLD/失败均保留，外部采纳仍为 false。第二轮 continuation 的新结果晚于本次会计快照，未追写进这份固定两比较。
