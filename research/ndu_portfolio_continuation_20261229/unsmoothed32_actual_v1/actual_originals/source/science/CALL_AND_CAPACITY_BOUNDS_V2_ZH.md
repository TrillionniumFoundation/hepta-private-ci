# 固定 32 案调用、位宽与原件容量推导
本稿是源级纸面上界；无 fixture 构造、候选或参考执行，不是实际耗时报告。

## 1. 算法组与完整批次
父 core 的单行组帽依次为 decode256、gate256、division256、compare1793、assign2048、pass8、increment255、checkpoint289、source_fraction1、output_fraction256，总数 5418。
64 行共用批次帽 64×5418+2=346754；两个额外 checkpoint 只在 batch_first/batch_final。
源 F64 共同单位为 2^-1074；最大正常字 1 对应整数 2^1074。
总源和至多 256×2^1074，乘输出分母 2^24 的中间量位宽不超过 1099；原 bound 门实际检查该位宽。

ones 完整行没有余量增量，八层 merge 每层恰 128 次比较、256 次赋值。
其真实分组依次为 256,256,256,1024,2048,8,0,289,1,256，总数 4394。
checkpoint 为 row_first1、decode16、gate16、merge255、row_final1。
于是下表必须由实际保存的 work 验证，不能只信任调用次数：

| 新案 | 尝试/完成行 | reserved | attempted | 必须保留的边界 |
|---|---:|---:|---:|---|
| P29 |64/64|281218|281218|完整 tuple 返回及全 64 行 work |
| R30 |2/1|4398|4398|首行和第二行无效首字 |
| R31 |2/1|4398|4399|第二行 decoded1、decode attempts2 |
| R32 |2/2|8790|8790|batch_final 首错、return_ready=false |
P29=64×4394+2；R30=1+4394+row_first+decode_block+word_decode；R31 下一个 decode 的 attempted 加一但不获预留；R32=2×4394+2。
固定四批 reserved 合计 298804、attempted 合计 298805。
24 行组保守预留 130032；加固定四批后已知桥计数≤428836/428837。
R13 的无 Meter 原字典单列，不把上述上界解读为完整物理费用证明。
通用预留分开列 row130032、batch1387016、solver320000000；异种单位不能直接换算 host 时间。

## 2. 点与库计数
2 个成功点有 3 个联合叶、6 个正 eta 项、12 个模型概率乘项；只有 P26 有 1 次 NDU backup。
两叶 outcome0 对每个模态需要 13 个 log range shift，另 outcome1 每模态 1 个；全两点固定 54 shifts。
原 P256 一次 inverse≤2 端点、≤256 iterations、≤257 h、≤20720 cosh 项、≤32896 log 项、≤2066 integer sqrt。
拒绝的两点在原准入阶段抛错，不应新增 evaluation_attempt 或 P256 计算。
成功/拒绝的每次原始 work 和库前后差均保留，跨调用汇总必须等于实际库总差。

## 3. 参考账
8 个正行的长度是 256,256,256,256,256,2,3,255，总和 1540。
每个 reference 行有 decode/normalize/division 各 length，排序一次；全体 checkpoint=3×1540+2×8=4636。
参考增量≤Σ(length−1)=1532，不强制其不同算法组数等于候选 merge 组数。
所有批次已完成行均是 P01 源字的精确复本；68 行逐件验证后复用其结果，不新增参考调用。
2 个点参考工作：root1、h280、leaf3、term6、log6、products12、mean2、variance_pairs4、dmean4、dvariance_pairs8。
点参考 checkpoint=P25的4+P26的300=304。计数进入和返回分别保存；任何中断不能补成完整账。

## 4. 单文件字节界的依据
使用紧凑 ASCII JSON（sort_keys、ensure_ascii、separators逗号冒号、末 LF），没有十进制浮点中间量。
原 row 的 word 固定 16 ASCII 字符；count≤2^24，输出 Fraction 的分子/分母≤2^24。
exact_source_sum 和 source_common_units_sum 的分子/分母仅需至多 331 个十进制数字。
typed word/int 元素保守≤48 B，typed输出Fraction≤64 B；typed tuple形式的两个 ratio字符串≤96 B。
原固定 label/context/model/task 字符串与 row scope 常量全部来自本包，不接收任意外来字符串。

由字段逐项计数：
- 一行 QuantizedRow typed 返回≤48 KiB：三完整轴分别≤12、12、16 KiB，七字段框架和源和/工作余量≤8 KiB。
- 一行 completed_rows typed work≤64 KiB：三轴≤12、12、24 KiB，固定标量/费用未知字段/工作字典≤16 KiB。
- 一个 active row≤64 KiB；全局工作表及 framing≤16 KiB。
- P29 INPUT≤1 MiB；RETURNED≤4 MiB；WORK≤5 MiB；其 ENTERED+CHECK≤128 KiB。
三失败批次最多保存两行，全部五类主体和固定异常双份可用每案 1 MiB 保守包围。
单行各案 INPUT/RETURNED/WORK/ENTERED/CHECK 合计≤256 KiB（包括最大 257 维非法输入和固定 traceback 保留）。
固定点只含 2 模型、2 模态、1 context、2 label、至多 3 节点；P256 有效端点≤270 bits，实际同点分式/固定输入不超该小轴。
为点的五文件合计预留每案 2 MiB，远高于有限字段上界；任何异常字符串仍由 error_record 截断。
8 个 exact-row reference 每案三文件≤256 KiB；两点 reference 每案≤1 MiB。
失败诊断的原 traceback 截断至 8192 字符、消息至1024，secondary≤32；此诊断上界不等同能保证存储失败后的完整写入。

## 5. 目录上界及名单
正常主体保守总额：
24×256 KiB +4×2 MiB +P29的12 MiB +3×1 MiB +8×256 KiB +2×1 MiB =33 MiB。
为 source/module/seal/manifest、实际钟/异常元数据、局部检查摘要另留 15 MiB，正常保守总额≤48 MiB<64 MiB。
每文件独立帽 8 MiB，大于完整 P29 WORK 上界；不把逐行逻辑数组大小误当 JSON 保留大小。
固定源路径有限且输出 root ASCII≤1024 字；输出相对路径由 whitelist 限制，不接收任意长目录名。
Python 型别捕获结构上限 200000 visits/64 depth/4096-bit普通整数；实际 P29 单个 typed 工作原件少于 110000 visits。
普通返回、工作和输入分文件，最大对象没有把它们再拼进另一完整复制。
本次冻结为87个payload、38个活动Python文件和4个动态alias；两份source身份表各87行，模块身份表只列实际已导入者。按ASCII root≤1024字及固定相对路径计算，上述15MiB metadata余量充分。超过任何实际writer帽均拒绝并保留失败，不能截断成功输出。

正常名单：17 顶层 +32×5 case +10×3 reference=207。
允许全集：207+32 case OBSERVATION_FAILURE+10 reference OBSERVATION_FAILURE+1 FAILURE=250，低于256实际文件帽。
封存集合：32×4+7=135，不包含之后的 CHECK 和参考。
Store 按真实已写字节累计，manifest 本身纳入 byte/file 固定点；部分文件仍被扫描。
正常态的全名单只在科学结果、清理、最终 exit0 及外部完整读回一起成立时具有通过含义。

## 6. 时间/失败界
共享 phase240s、最多30s清理、外层300s；1 affinity/AS512MiB/FSIZE8MiB。
这些是未来必须绑定的限额，不声称所有 Python 大整数或 64 行捕获已实测在240s完成。
输入、保留、checksum、参考和目录扫描都消耗同一资格时间；没有免费 oracle 或离线省略的日志成本。
在预声明回调与预算负例以外，任何真实过期、IO、OOM 或计数不符都是整个资格失败；不能自动重试。
