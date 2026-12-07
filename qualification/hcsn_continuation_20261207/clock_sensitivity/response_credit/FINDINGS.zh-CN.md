# 响应合同下的局部 eligibility 与独立 credit：零更新诊断

## 结论

在正确的双轨响应与已对齐头目标下，HCSN 的原一维反馈增益方向包含可测的
TRAIN span 外分量，但还不是稳定的全任务改进方向。一个 hidden seed 的
两个 VAL 世界方向冲突，另一个同向但很小。普通后端也有相应信号，
目前没有根据盲目扩展高维 R 搜索。

源码冻结 `e80d5b594768a7789b8832b0974cdbb534affa14`。
ROG job `1a2516761b0-e37d-18f75` 实际退出 0，墙钟 6.472621 秒。
仅旧 TRAIN/VAL，各前 64 个实例；40 实际 checkpoint 编码，
0 个新 head fit、0 个状态参数更新、0 个新 population，未读取 fresh check。

## 机制与数值正确性

非线性两个轨迹均依赖 theta，正确 eligibility 是 E_real−E_reference；
不能将匹配参考当常数。ordinary linear 在已证明单轨差分上求导，
保留固定 recurrent normalization，使用原 linear_step 的解析 eligibility。

实际完整 augmented A/A' 包含原固定 ridge principal metric 和 mesh 项。
用 QR 与两个线性方程求 W'，没有求逆。VAL 预测导数同时包含状态 eligibility
与隐式最优头的 W'，不是冻结头的曲率冒充重优化后的曲率。

theta=1 特征对上一完整 aligned-training 原件逐位重放，最大误差 0。
固定 +/-1e-4 仅用于导数验证，没有选择 epsilon 或挑选 theta。
最大 feature central-difference 相对误差 9.73409e-8；
objective 导数绝对误差 8.28315e-11、相对误差 5.44593e-7。
QR 方程相对残差最大 8.18852e-14，envelope/full derivative 抵消误差
5.26348e-15，原头 stationarity 最大 1.68140e-14，均通过冻结容限。

## 各后端与种子的实际结果

TRAIN g 是含固定正则与 mesh 的完整 profile objective 梯度。
VAL 两列为包含头运动的对应世界 NMSE 导数；TRAIN 梯度同号代表
沿 TRAIN 负梯度微小移动时，该 VAL 世界也预测改善，仅是局部信息。

| 后端 / seed | TRAIN g | span 外 eligibility 范数比例 | VAL linear 导数 | VAL nonlinear 导数 |
|---|---:|---:|---:|---:|
| HCSN / 860201 | +7.22999e-5 | .0860651 | +2.09460e-5 | -4.22406e-5 |
| HCSN / 860203 | -7.68585e-6 | .1080325 | -1.32355e-5 | -4.54260e-6 |
| tanh / 860201 | +2.58275e-4 | .1088664 | -2.20565e-5 | +3.17256e-5 |
| tanh / 860203 | -4.30773e-4 | .0499784 | -4.62182e-4 | -6.49597e-4 |
| ordinary linear / 860201 | -9.10536e-4 | 5.90557e-6 | -3.90600e-4 | -7.36310e-4 |
| ordinary linear / 860203 | -7.85308e-4 | 2.28815e-6 | -5.05712e-4 | -9.81654e-4 |

HCSN 201 若沿 TRAIN 方向降低 theta，linear 世界局部改善而 nonlinear
变差；203 两世界同向，但梯度幅度较小。tanh 有类似混合与同向两个情况。
ordinary 新方向比例极小却有更大的同向 VAL 导数且其前轮实际预测更强，
说明 span 外比例本身不能作为后端优势、任务收益或信息量的替代指标。

HCSN 两个 profile GN 曲率为 1.07190e-5 / 6.25183e-6；
它们是近似曲率，不是每次更大参数步都下降的证明。
HCSN unregularized TRAIN span residual NMSE .0037524 / .0038901，
tanh .0038318 / .0033739，ordinary .0036923 / .0036970。
各方仍有残差，不能据此判定谁全局不可表达。

## 与旧 raw 诊断比较的边界

旧 raw 诊断的 HCSN novel-eligibility 范数比例约 .2–.3%，本次为 8.6–10.8%。
这两个比例不是只改变一个因素的对照：eligibility 由 real 改为 real−reference，
投影空间也由含截距/age 的 29 维设计改为 26 维零点保持设计。
因此只能说正确 response 合同下存在较大的局部 span 外分量；
不能把全部增幅单独归因于背景消除，更不能把 8–10% 范数比例说成新预测
信息量、误差改善百分比或全局表达能力。norm fraction 的平方才是对应能量比。
此前 matched-null 干预降低时间偏移的证据独立于这个局部投影比较。

## 成本、原件与下一步

实际编码 HCSN 4.716580 秒、tanh .984135 秒、ordinary .382128 秒；
诊断主体 6.217628 秒。40 次编码和六次 QR/投影导数计算全留，未以零 head fit
宣称零计算成本。没有执行参数更新、接受候选或访问新的资格集合。

metadata 原件 13,216 字节、7 成员、25 source pins 全核验，
SHA256 `8dcd0678d4eb0dac91c0dea3aba48cea96008e43662491daa4ba4cfc9f29923c`。
2,709,900 字节原 NPZ 留 ROG，SHA256
`9b7b63445192e8e7e9595865dcaf9ee81bc44569e3c94edd0f4e52a98c962286`。
具体原路径、固定-version 传输和 source 检查见 REMOTE_RAW / TRANSFER。

若后续学习，只应选择具有明确机制解释的少量独立反馈方向，并给 ordinary
相同参数自由度、优化和验证预算；必须实际更新、保留概率/mesh/slow-owner
约束并另封新鲜测试。当前结果没有完成真正状态学习收益，也没有解决原第六份
UNKNOWN clock 确认，更不证明 RSI。
