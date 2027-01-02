# Contact V2 唯一实际：原件缺失后的有限独立复核

## 结论和范围

保留根记录状态 **OBSERVED_PASS_WITH_ORIGINAL_RESULT_AND_START_UNAVAILABLE**。已保存外层记录确实报告首次运行 accepted=true、exit0，保存摘要与冻结源码公式相符；本次不能给出完整原始 RESULT/START 的独立验收。

本次只进行了一次纯保存数据/源码公式复核，207 项检查全部相符。没有导入候选、调用 solver/reference、isqrt、模型、训练、H、Rust 或 CI，没有重构缺失 RESULT/START，也没有重放原七例。207 是本次有限审阅的检查数，不是原资格的 193 项检查重放或升级。

输入是根完整保留恢复包 a7573e4f85d03d5a001ada2b6c9536b89f14c6fb，49284 B，SHA256 239ef7b773347ea428fbdf65367b27f3dbb2025dc378393aea77cb166aa4f5af；冻结源码是 27ae53941cdd4796bb72c91265b666625e4a0802，286243 B，SHA256 4eca4165624366c48f2a84e76be3b7a2e2b96c176a0552fba616a9837533f962。前次完整源码独审为 3961e04209df69cd309607e9bd2d553b3a58a4b2；本次不把前次源码审阅当实际验证。

## 1. 哪些原件完整保留

- 完整 stdout：514 B，SHA256 9ddf0ce18d7b5fa461561edaa96f22e9fde3bb0b70fc51e391b7a2abe607fa95，含 accepted=true 和原三输出 pin。
- 完整 stderr：0 B，SHA256 e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855。
- 完整 FINISH：662 B，SHA256 5192b1ef189ba7f643fca0d4b0158df00fea4f6974c16b12213c051115491bd7；status=PASS，first_error=null、secondary_errors=[]、signals=[]，原输出记录含 fsync/close 成功标记。
- 原启动/返回工具记录：dd1a6e、session51311；终态33a928 exit0。外层分流由 create-only shell 重定向保存，没有追加求解调用。
- PREPARE_RESULT、RUN_FREEZE、EXECUTION_REQUEST 全文保留。

RUN_FREEZE 为1891 B，精确 SHA256 为 3023c78c00b01bab5dd9ddfcdb30b52e329210fe6fde56f5a35b155cfa989001；EXECUTION_REQUEST 为 940 B / 9dd4658b792a4a7dea13c81c7cc6b33a2d66923bde0e92aa32aac2eba3583c49；PREPARE_RESULT 为 5458 B / f54ec3afbdef77f6d97436812f5669e24e5ba1b564adf900571b27cf5b3b51b3。准备时解释器身份、源码 pin、8 个 AST/11 次读取与候选 0 调用均是原准备记录，不能代替实际运行后的源码身份。

本次复核只引用以下缺失文件的原记录 pin，未取得其字节：

| 缺失原件 | 原记录 bytes | 原记录 SHA256 |
|---|---:|---|
| RESULT.json | 264268 | 71312e8666a76ace7ebc85175a9c7160775e5b1de02e67f419206882be1ea2cb |
| START.json | 8739 | f2abc2816e920c6e9438792136bc314d7eb4a25e8dec5ad62101cd6ac8f348bc |

缺失文件的 hash 不是文件内容恢复；FINISH 的成功留存标记也不表示当前仍可独立读取原文件。

## 2. 已保存摘要与固定输入相符

原 saved decoder 输出曾报告 193/193、checks_false=[]；本次只能确认该摘要被完整保留，不能逐个重查那 193 个原检查对象。下表中的算量来自保留摘要，不是本次重新执行的算量。

| 固定行 | 原摘要状态 | moment | cell 尝试/进入/返回 | 原算量 |
|---|---|---:|---:|---:|
| CONTACT_TWO_STAGE | RETURNED | 3 | 1/1/1 | 194 |
| CROSS_ZERO_MEAN | RETURNED | 3 | 1/1/1 | 147 |
| ONE_COORDINATE | RETURNED | 3 | 3/3/3 | 270 |
| SINGLETON | RETURNED | 3 | 1/1/1 | 81 |
| BETA_ZERO_CONTACT | RETURNED | 3 | 1/1/1 | 194 |
| INTERRUPTED_SPLIT | EXPECTED_REFUSAL | 3 | 3/2/2 | 306 |
| R_TOO_SMALL | EXPECTED_REFUSAL | 3 | 0/0/0 | 85 |
| 合计 | 7 进入、5 返回、2 预期拒绝 | 21 | 10/9/9 | 1277 |

本次对这些整数独立加总相符。摘要的 9 个 objective/root 返回、1 个完成 split、0 old_solve/model/provider 调用与固定源码菜单相容。它们仍是原摘要中的观测声明，不是逐条丢失 journal 的重新计数。

## 3. 精确数值和量词核对

### 双阶段 root 与目标 1/4096

冻结输入的两 law 为 S：均值 -1/2、二阶矩 1/2、方差 1/4；R：均值 -2/5、二阶矩 4/5、方差 16/25。直接按固定原子有理数求和即可得到，未运行 Bellman。

root box 为 [-1/2,-2/5]×[1,27/25]。中心两个 G 分别为 -23389/41600 与 -23129/41600，所以摘要 M=-23129/41600 与 R 相符。半宽误差项是 89/41600，原摘要上界 U=-36/65 正好是 M 加误差。

所存 R 的 J 下界为 -25551780697119446281/46116860184273879040。原 gap
26351147156174513/119903836479112085504
与 U−L 完全相等，并严格小于 1/4096。此处只是验证所存有理数和公式，没有恢复原 root 调用对象。

### 单坐标与目标 1/512

FAIR law 为公平 ±1，均值0、方差1。父格 [0,0]×[1,3/2]，两 child 为 [0,0]×[1,5/4] 与 [0,0]×[5/4,3/2]。

三格的 (M,误差,U) 分别是：
- (-17/160,1/160,-1/10)；
- (-65/576,1/576,-1/9)；
- (-73/704,1/704,-9/88)。

active_cover=[1,2] 时，全域上界为 -9/88。所存 incumbent 下界为 -7640891576956012809/73786976294838206464；两者之差
1039459014823158627/811656739243220271104
与摘要相等且不超过 1/512。不能把父格仍保存的 incumbent 误认为覆盖仍用父格；覆盖和 incumbent 来源是两个独立字段。

### 跨零、退化与 beta=0

CROSS_ZERO_MEAN 的三 law 是常数 -1、常数 +1、公平 ±1；中心 G 为 -177/160、143/160、-17/160，误差17/160，故上界和 POS 的下界均为1。跨零时最小均值平方必须为0。

SINGLETON 的 M=U=L=-1，误差和 gap 均0。BETA_ZERO_CONTACT 的 M=U=L=-2/5，误差和 gap 均0。beta=0 的原实现仍计算所选 law 的 root；本次没有把它改写为未调用 root。

### 中断 split 保留父 cover

INTERRUPTED_SPLIT 保留 active_cover=[0]、partial_bound_available=true。父 U=-36/65 和父完整 gap 仍在；其 gap 大于该行的严格目标1/1048576，故不能报目标完成。

第一个 child 的 M=-7587/13600，误差41/40800，条件上界为 -142/255。这个条件上界严格低于该中心返回 R 的全局 J 下界：R 的接触点不在左 child。它并非全域上界，不能与全局 incumbent 单独比较，也不能据此丢掉未完成右域。

第二 child 仅有 NOT_STARTED_WORK_LIMIT，无 M/J/U；保存错误消息恰为 “contact cell-call budget exhausted with covering parent retained”。source 要求两个 child 都完整才退休父，保留摘要与此相符。本次没有拿 source 预期的 pending_split 完整对象冒充实际仍存在的原 journal。

R_TOO_SMALL 保留完整拒绝消息 “contact lambda upper does not cover moments”，moments=3、cells=0、active_cover=[]、last_valid_bounds=null、partial=false。冻结输入要求 upper=1，而公式 target=29/25，源级拒绝条件成立；实际完整 domain 对象缺失，不能逐字段验回。

## 4. 根区间与直接 law/G 的检查方法

本次 checker 从已保存下界分数恢复 2^64 格点整数 k，只用乘法验证
k²·den ≤ num·2^128 < (k+1)²·den；
精确平方则检查上下端相等。没有调用 isqrt 或其它平方根程序。

9 个已保存 root/J 区间与对应固定 law 的方差、beta、delta 相符。这里 k 是本次从所存 band 推出的整数，不能标为原 missing returned_isqrt 字段已经读回。

13 份 law、15 个中心 G 都从冻结 CONTACT_INPUTS 的原 atom 定义直接作有理数求和；它们只校验摘要公式，不是重新获得原 reference journal。完整输入和 source 没有任何变更。

## 5. 从缺失原件无法检查的具体项目

1. 无法用 RESULT/START 原字重算其 whole SHA；现有 pin 只说明原记录声称的身份。
2. 无法逐字段核实际 before/use/after 源与解释器 stat/pin；摘要只保留角色名，完整准备记录不能替代实际 after。
3. 无法核21个实际 moment 返回/部分和/操作顺序及完整 domain trace；源定义的直接计算只能提供公式反查。
4. 无法比较9个原 root row 的输入、integer quotient、returned_isqrt、见证中间数；本次只验证保存 band 的数学性质。
5. 无法核13份原 reference whole law journal 与15份原 G 对象的完整字节。
6. 无法核所有 split children/pending/box/history 字段及异常时每个中间值；仅核到摘要的 cover、状态和所存 M/U/J。
7. 无法重查193个原检查对象和各自证据；只保留 count、全部通过摘要。
8. 无法完整核实际 CPU/affinity/nice/磁盘等 START 事实；FINISH 和外层流完整，不代替 START。
9. 无法重建完整科学首错/次错 journal 和所有失败前缀；完整 FINISH 所列空错误只适用于该终态文件。

因此最终结论是“原观察通过，保留摘录与源公式独立一致，原 RESULT/START 不可得”。本报告不将其改成完整 qualification 验收、完整物理 provenance 验收或原件完整归档。

## 6. 独立交付

SAVED_EXCERPT_CHECK.js 保存本次一次性纯数据检查源码；SAVED_EXCERPT_CHECK_RESULT.json 保存207项逐条结果与派生分数。SOURCE_JOIN.json 标明所有原来源、存在/缺失范围。root 负责普通 ref 发布；本次不再复制归档整个旧源包，也不重跑任何原菜单。
