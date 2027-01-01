# 第二轮反例审计与只读接线合同

日期：2027-01-01。本轮用另一套精确概率代码核查 THEORY_ZH.md 和 qualify.py；没有导入或修改原qualification，没有启动云资源。“独立”指另一轮推导和实现，不是外部机构审稿。

## 1. 审计发现

TV倾斜界、当前marginal投影界和原过滤/潜路径枚举结果成立。主文已补假设7：运输、采样、选择机制在既有证据条件下不再提供隐藏状态信息，或其发生/未发生/等待/到达顺序的likelihood已纳入E。否则合流只说明固定materializer输出相同，不保证它等于完整现实观察历史的Bayes后验。

## 2. TV界的另一推导与边界

设dQ=(L/Z)dP，Z=E_P L，0<m≤L≤M。当前marginal的密度比是 E_P[L|X_T=x]/Z；条件期望仍在[m,M]内，所以可直接在marginal应用凸性论证，或先在轨迹上证明再用投影收缩：

\[
TV(P_T,Q_T)\le TV(P,Q)\le\frac{(M-Z)(Z-m)}{(M-m)Z}
\le\frac{\sqrt M-\sqrt m}{\sqrt M+\sqrt m}.
\]

固定Z的界由|L−Z|端点弦线得到，最大点是Z=√(mM)。M=m单独处理为0。二元恒等演化可达等号，所以只给m,M的普适界紧；不表示每个固定混合过程都能达等号。本轮另有path TV=1/2而当前marginal TV=0的完全混合例。

独立程序构造00、01、10、11四条路径，遍历4先验×9转移×4因子行=144次检查，全部验证marginal≤path≤range bound，144次投影都严格；另有恒等转移等号例。4个因子行中第3、4行相同，整体只有2种归一化似然比，所以144不表示144种不同模型。程序不调用原过滤/推进/归一化函数。

## 3. 条件反例

- **动作选择**：X均匀，策略按90%准确私有信号选A。观察A=1后P(X=1)=9/10；无环境影响的外生do(A=1)仍为1/2，TV差2/5。相同动作字符串不等于相同条件模型。共同历史可测、随机性条件独立的策略则不额外提供隐藏信息。
- **到达选择**：两个恒定读数，A先到在X=0/1下概率为9/10、1/10。完整顺序给posterior=(9/10,1/10)，只保留最终读数得均匀分布，TV差2/5。
- **相关sensor**：各自正读数概率均为1/2，但联合正正概率在两X下分别9/20、1/20。正确posterior=(9/10,1/10)，错误乘marginal得到均匀分布，TV差2/5；各自常数likelihood推出的δ=0不适用。
- **乘积范围**：只有L=∏L_j是真实联合因子且各范围在同一基础条件分布支持上有效时才可乘范围。不要求L_j作为X的函数独立。有效范围比4×9的例子达到5/7；相反方向因子可相消，范围乘积可能很保守。
- **零似然**：P=(1−ε,ε)、L=(0,1)给TV=1−ε；ε=1/2、1/10、1/100、1/1000精确复算。m=0无统一严格小于1的普适界。L全零则Z=0，条件化未定义，必须拒绝。

## 4. 原程序精确覆盖

| 项目 | 范围 |
|---|---|
| 模型 | 一个二元Markov参数化，四唯一事件时间0、1、1、2，终点3，三次非恒等转移 |
| oracle | 枚举2^4=16完整潜路径，逐路径乘初始质量/转移/原发生时刻因子，再按终点分桶 |
| 独立性 | 不调用materialize或advance，但共享normalize与可信输入常量；不是所有代码与数据来源完全独立 |
| 180排列 | 6!/(2!2!)；155种首次见到唯一观测的发生顺序有逆序 |
| 1080前缀 | 180×6，实际只有15种非空唯一证据集合，不是1080个独立数据集 |
| 360 no-op | 每条排列两次重复，按原来源键识别 |
| 6合并顺序 | 三条带共同祖先分支的3!顺序；是集合并集，不是生产分裂/迁移/队列并发 |
| 冲突 | 显式测试同key改发生时刻，未逐字段测试所有篡改 |
| 165范围检查 | 5个平方范围比×33先验；5达界例包含范围比1的平凡情形 |
| 64异步轨迹 | 64个六位周期延迟模式，每条24事件、固定交替更新；不是所有延迟序列穷举 |
| 未覆盖 | 真实四相参数、HIA误差、生产owner/队列、丢包/撤销、watermark、跨模型迁移、闭环动作和RSI |

AST核验oracle直接调用Q、len、normalize、product、range。原脚本是可信常量参考，不是任意prior/transition的生产输入验证器。

## 5. u64 wrap HIA guard复核

Q=2^24，合法域1≤m≤M≤4095、0≤d≤Q内：

\[
m(Q+d)^2\ge M(Q-d)^2\iff d/Q\ge(\sqrt M-\sqrt m)/(\sqrt M+\sqrt m).
\]

Q±d非负，开平方移项即得。左乘积最大2^62−2^50，右乘积小于2^60。合法域所有中间量不溢出u64。非法输入的纯wrap运算无trap/除法/内存，可先算后与原输入unsigned合法域布尔值合取返回false，不要求前置拒绝。

草案所有值是u64，int.*.wrap，effects为空，按type-directed unsigned比较语义成立；实际机器码由HIA验证承担。m=M,d=0应true；m<M,d=0 false；合法d=Q true；m=1,M=9,d=Q/2等号true、d−1 false；m=1,M=4最小d=5592406。

关键高位角落m=M=1,d=2^63必须false。若delta_bounded误用signed比较，d被视为负数且模平方两边相等，会错误true。2^63本身是binary64精确数。根代理将保留初版401case记录，以完整UTF-8 JSON artifact字符串冻结含高位值的v2，避免先JSON.parse丢失u64；实际HIA执行数与结果待回执填写。10,000个本地Python宽字对照不能计为native覆盖。

## 6. 最小只读合同

复用现有 `CellOwnerJournalV1::witnessed_history`：原锁定文件、1..64精确commit、最多1 MiB材料、核验完整suffix与最终witness、恢复cursor、不修文件、不调用模型推理。

首个扩展只做同次有界扫描的只读投影：原frame/scope/operation/request/epoch及checkpoint；已保存kernel time与sensor slots、模型/schema；原provenance是否完整；发生时间/选择机制是否有合同；replay所需历史是否齐全。不新增writer或权威ledger。

当前commit保留tick数值和receipt，但未直接证明原sensor occurrence ID、依赖组和到达机制。legacy应返回RetainedNumericsOnly；不能把operation_id、input_digest或child scope自动作为独立观测身份。材料充分后才由无副作用派生重放器输出诊断posterior，不写live checkpoint或授权adoption。

Phase首次step以dt=0初始化；已有时间游标后的step要求dt≥1微秒，每tick仅两个sensor的−1/0/+1。任意同刻多观测或同sensor多采样不能压成一个符号或伪造1微秒间隔，未支持的因子分组应明确拒绝。

## 7. 最小测试建议（未执行）

1. 历史读前后文件/witness/cursor/数值状态保持；完整性失败仍按原合同fence。
2. 其他partition推进后仍返回原operation的frame，不以共享当前head替代。
3. legacy缺来源返回numerics-only，不补造sensor ID。
4. 不同child operation同origin在派生因子中只计一次，原日志/lineage保持。
5. 同origin改sign/time/model/raw record拒绝，不能last-write-wins。
6. 按原时刻重放迟到观测；不得自动retime。
7. 同刻多因子超出ABI明确拒绝，不伪造间隔。
8. 同形状不同模型/latent/epoch拒绝直接融合；同模型clone保留origin。
9. 相关sensor或信息性到达未建模时不返回exact Bayes结论。
10. suffix/witness损坏沿原fence；墙钟/当前head不冒充来源watermark。
11. 保留64查询/1 MiB容量拒绝与查询错误的原语义。
12. 只读/拒绝后冷恢复保持原持久状态；旧历史不是当前采用资格。

## 8. 本轮执行

`independent_audit.py` 本地exit0，144项marginal比较及上述选择/相关/乘积/零似然反例完成，结果见INDEPENDENT_AUDIT.json。原qualification未改，生产源码未改，未启动云资源。
