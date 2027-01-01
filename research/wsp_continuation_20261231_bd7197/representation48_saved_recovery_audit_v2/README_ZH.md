# Representation48 保存数据恢复后独立重核 v2

本包保存的是**新身份的保存数据复核**及其真实外层终态，不是丢失旧报告的重建。原科学只执行过一次；本次没有重新调用模型、scorer、滤波器、oracle、RNG、求解器、拟合、SDK或native。

## 两项历史分别保留

- 原科学：`wsp-bd719729-representation48-fixed-head-once-v1`，H job `1a2d25f0706-5600-16e5`，权威 succeeded / exit0 / complete / durable。
- 旧独审：当时观察PASS，但62221B、SHA `d164b6d0e47ba179563519df0af617afcc598eb0f3777d9fe54db4a71b647ddc` 的全文在executor失存后仍为MISSING_ORIGINAL_BYTES。
- 本次独审：`wsp-bd719729-representation48-saved-recovery-audit-once-v2`，Root唯一exec 9533e2/session82100→b0411e，实际外层exit0；外层0.7354880639977637秒、脚本stdout记录0.559224187003565秒。其新增重计成本独立于原科学/原独审。
- 新完整报告：`actual_once/INDEPENDENT_SAVED_RECOUNT_REVIEW.v2.json`，62608B，SHA `28431a32ca89f5fce304aa7c6f5997e4fe30ca1d9b0b264352a2ad3d578dc914`，review_pass=true。

原准备阶段SOURCE_FREEZE与ROOT_REQUEST中未执行字段按历史原字保留；下面的实际终态另立对象。不得把历史false改写，亦不得把内部intended_exit代替外层exit。

## 实际核验范围

完整ZIP151成员/7613663展开字节CRC和SHA，58源、70输入身份；64完整预测和64评价，1920保存分数动作、2112逐条0/1回报、128精确Brier、128保存NLL的汇总、86配对对照、66方法族聚合全部通过。没有重算log；原NPZ/原Gaussian状态只哈希，不重新数值解码。本次读取旧混合INPUTS的4096观测与4096 latent值，以核验已保存标签来源；它们早已暴露，不能称新盲测。

来源支持是原冻结source控制流加成功的typed封存/fsync回执；没有另造可信物理时间戳证明。所列runtime前后哈希相同，不等于完整操作系统镜像资格。

## 主HCSN固定head的结果保留

以下正确数直接摘自此次保存件重核报告，分母各为32依赖流/16独立seed-pair：

| 固定设计 | IID | high-hazard |
|---|---:|---:|
| ORIGINAL_JOINT | 22/32 | 22/32 |
| ORIGINAL_INDEPENDENT | 22/32 | 26/32 |
| GAUSSIAN_MARGINAL_ONLY | 22/32 | 26/32 |
| GAUSSIAN_INDEPENDENT | 20/32 | 26/32 |
| GAUSSIAN_JOINT_PUSHFORWARD | 20/32 | 26/32 |
| 原joint的Z边际 | 22/32 | 26/32 |
| Gaussian joint的Z边际 | 22/32 | 28/32 |
| LAST_OBSERVATION | 24/32 | 28/32 |

IID上两个Gaussian设计退化保留。high-hazard固定head的改善不等于Gaussian full-joint必要性；原joint去关联设计也达到26/32。全部33方法及86对照均在完整报告，不依据本次数值筛掉负结果或选择新参数。没有新增置信区间/显著性检验。

回报仅为终点二元Z判对记1/判错记0，不是交易收益、累计错误、停止/Reset或Continuation Q/NDU控制。经验均值/方差不能直接升级成总体金融NDU或生产采用资格。quality_adoption=false，new_blind_holdout=false。

## 公私保全

原2.6MB完整科学ZIP、私有逐行索引及完整新审计目录只放私有Library包。公开树只含源、精确差分、固定输入描述符、聚合报告和安全外层观察。外层558B原观察未含nonce/凭证，按原字改用中性公开文件名；逐行索引不进入公开树。原source-only12文件全保留，24个非main检查函数/类AST与旧checker相等。

所有数字均来自已保存结果/原字元数据；本次发布打包不重复审计算法或科学。
