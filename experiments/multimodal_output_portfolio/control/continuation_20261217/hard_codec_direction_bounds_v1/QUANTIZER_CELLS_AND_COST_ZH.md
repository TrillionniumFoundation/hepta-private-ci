# 量化单元、证书接口与有限成本

静态补充；没有新数值运行。原R3 producer/cold不变。已给出的THEORY与FEEDBACK两原件保留，R3随后cold正常的事实另见EVIDENCE_UPDATE。

## 1. 完整量化边界与偏差

整数RNZ输出z的preimage：
- z偶数：[z−1/2,z+1/2]；
- z奇数：(z−1/2,z+1/2)。
再交实际合法域。audio可除32767得到raw区间；image/video必须先经过实际两次RN64，不能拿理想逆像当机器cell。可在有限F32网格用单调性求preimage，任何二分预算必须事先固定。

给机器pre-rounding锚点s0及经过证明的位移包围[d−,d+]，输出整数包围为RNZ(s0+d−)到RNZ(s0+d+)。image/video中的s0必须是真实s8而非理想127.5(v+1)。整段落入一个cell则证明整数不变；横跨阈值必须保留两侧，不能为光滑性丢掉一个端点。

解析评分qsoft(s)=1−Σ(s−y)²/B用于证明，不冒充Torch F64 reduction的逐字输出。e=z−s、z=RNZ(s)时：
    q(z)−qsoft(s)
      =[−2Σ(z−y)e+Σe²]/B
      =[−2Σ(s−y)e−Σe²]/B。
因此
    |q−qsoft|≤Σ|z−y|/B+n/(4B)
             ≤sqrt(1−q)/L+1/(4L²)。

这只是codec层。image/video若用理想仿射s，还须增加F64 affine误差；直接使用实际机器s8可避免该混淆。

锚点偏差β0=q(z0)−qsoft(s0)若由原head词/目标精确恢复，候选满足q(zλ)−qsoft(sλ)≥−ζλ，则
    Δq≥Δqsoft−ζλ−β0。
合法一侧reserve可取max(0,ζλ+β0)，不必总把锚点也界成最坏负误差。它不能将Δqsoft自动替换成λa；hard反馈造成的head变化仍需包围。

## 2. 最小只读证书字段

未来证书只消费既有/独立接收数据或已证明区间：
- 原/候选checkpoint身份与原θ0范数；
- targets、原κ、payload/leaf索引；
- 真实F32 actor词；
- numeric已验证整数样本，或带来源证明的head F32区间；
- first-feedback实际F32词；
- 若报告模型余项，再读原represented a与λ，不重算VJP。

每坐标输出exact κ、checkpoint、law、SSE下界、route来源、quality lower、signed b、λa、Ecert、是否足以覆盖原门，以及缺少的假设。evidence_kind必须分actual_point、sound_enclosure、uncertified_predictor。仅Kc/历史Ê/head SHA时只能给第三类，不能生产保证性Ecert。

完整接收不等于96通过。真正θF仍需原完整三点冷加载、全部κ以及参数/保护/动作/domain门。

## 3. 当前产物的真实边界

coordinator归档保存候选payload bytes、decoded quality、policy/state词、head SHA；明确all_raw_head_tensors_saved=false。
- 完整独立decode后，实际sample可用于SSE/event/feedback检查；
- TREE的q足够作Q与M/P标量分解，不够定位sample事件；
- 不能从head SHA推回head坐标或所谓真实区间。

锚点8个proxy_forward/quality/context_XX/FORWARD.bin各3,647,856 B，合计29,182,848 B，索引1696段，含原F32 heads/线性input。可供固定状态17列走廊，但未来state固定仍须证明first-feedback不变。

R3 manifest 5e5dd84a47936cf3a9e2133d5787686f2ee9dcd3列出：
- PARENT_CELL_MODEL_CHECK.json：704149 B，SHA b4d36c55a90919a7756142403b2a29145ca1acf48814b441da44ccd4ebfac9cf；
- cells/lambda_1.json：233645 B，SHA f0d056ed4f8ac838378fd94dfc1f1494be48a6bc0c3411e207c5a9d1fcf98f1a；
- cells/lambda_1_2.json：233734 B，SHA 5b6a288fd94fd17c6187a86cfed406d3d0335ff92af3a521466fd258dca5af73；
- cells/lambda_1_4.json：234207 B，SHA 07f18cce611fea671d1ef7bdab2aab10ce583b7e000d5fa4b208a6a092a49822。

可以固定216节点，逐guard对账真实raw与预测余量。该诊断定位本次失守，仍不是下一方向的uniform界；本文未执行它。

## 4. 有限工作规模：只是纸面计数

每context每modality有19 payload；numeric长度合计31,360。8 contexts：numeric payload456，numeric坐标4,766,720；全head调用608，含text152。一个候选全部numeric F32词19,066,880 B；两端F32区间38,133,760 B；三候选14,300,160坐标。

两端SSE法每候选最多9,533,440整数平方，三点最多28,600,320，可逐payload流式。每sample平方<2^32；audio SSE<2^46；legacy加权SSE≤1024B_audio<2^56。有范围证明时可uint64累计；与一般κ分母比较仍需精确有理。

first-feedback共48个numeric首次payload/501,760 samples：audio16个/256,000 samples/240 bin整数和；image-video32个/245,760 samples，变化后须核CPython操作或原bytes不变。

routing每候选72节点，每节点10个floor行+至多6个winner–loser行，另正性/合法性；三点至多3456个五词整数contraction，不包含新增K/VJP。

神经interval forward不在此廉价菜单中：numeric head理想线性项已有4,766,720×16乘项，区间传播还需额外运算与可信tanh/softmax/FTZ界。没有实测不能宣称适用原180CPU/240wall。

仅允许K个numeric输出row且已证state固定时，row参数17K，最多152K个view走廊。K、事件pattern、一次求解上限必须提前冻结，不能失败后不断增加。

## 5. 明确的失败出口

新head-only/feedback-invariant子族需分别保留：shared走廊无见证、求解未完成、机器包围未认证、整数事件覆盖不足、真实反馈/law不保持、原96/domain/norm/cold失败。都不推出全局不可行，不改κ/半径/H/S。

本稿不启动新候选。R3 cold随后正常及full93 tail-repair另记证据附录；旧THEORY“cold当时尚待”保持其时间语义。
