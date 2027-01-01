# Physical4：固定见证的 raw JSON 容量证明与最小正常收取接口

## 1. 结论与当前状态

原 physical4 协议的 44.125 MiB 是 common/packet/reply/merged 的通用上限之和，尚未运行测量。它加上原输入与日志形成的 50 MiB 方案不能直接用于正常 public-ml-600s-work1g-art32m-v1 的 32 MiB 工件门。

对本次已经冻结的真实 Schur 见证，可以给出更强的、执行前成立的容量证明：228 个共同乘子分数只出现三个不同分母字符串；不用计算其数值乘积、gcd、lcm，也不用重新生成候选，就能证明每份原始 reply JSON **小于 2,503,109 B < 3 MiB**。保留四份完整原始 JSON，仍可使完整 ZIP_STORED archive <30 MiB，外层 OPERATOR_RESULT <=512 KiB，合计<32 MiB。

本交付不采用新的编码格式。physical_replay.py、affine_actual_spec.py 与原 freeze 全部保持原字节；共同版本、四块范围、sealed candidate、原 D 及完整4/4 merge 规则不变。新增只有固定容量清单、一次 raw driver 和流式 archive helper。

当前为 PREPARED_NOT_EXECUTED。完成的是固定 Git 原见证全文字节身份、一次 JSON 解析及228项 token长度元数据观察；没有 F32/NPZ 解码、Fraction 计算、prepare/generate/merge、求解器、模型、RNE、云作业或ref更新。未执行的 hex-retention 替代快照保留历史，但不进入此主交付。

## 2. 原件与版本范围

原源码 tree：3b0d35d1fc30cc6f22d7b5dc3ee3e22d51bc4b5e。
原科学来源 commit：7dd45d79122ae19cdd0793598ee369973e0c912a。

本次见证 Git blob 6934367c8e3eef6d619513bc5095032826b6e3d8：
2,778,927 B，SHA256 7dabb75f9ca4d16675b3b6fda055dc914668eedbdc5d1797c8dcabed1d4b3031。全文 UTF-8 大小/SHA 与原 pin 完全匹配后才做元数据分析。

四份实际原输入共2,880,097 B，完整身份/固定commit路径见 INPUT_BINDING_V1.json：
AFFINE_INPUT_V1.json 86,463 B；
SCHUR_WITNESS.private.json 2,778,927 B；
SCHUR_SUMMARY.json 8,293 B；
原 OUTER_RUN_RECEIPT.json 6,414 B。

原 prepare 会再次核验四件原 SHA、旧正常终态及 source/input before-after、summary/witness 交叉身份、joint rank76、228个旧零残差、dual/candidate/最小半能量、parent/capsule/call IDs、protect32→teacher12→已曝光parent32 的列顺序和原 D 合同。本留存层不省略这些门。

新 source freeze SHA 会进入 common 的 replay_source_freeze_sha256，原 Schur freeze仍单独保留。四块都从本次准入后的同一 common 字节取得 expected_context_sha256。不能用worker自行提供的另一context代替。旧版本、错packet、重复块或缺块仍由原代码拒绝。

此处复现的是已封存的精确有理候选。原native88通过属于另一个已完成的原生验证；这里不重新运行它，也不把exact replay自动称为F32发布、WSP消息、多主机运行或active owner CAS。

## 3. 固定 token 观察

FIXED_WITNESS_CAPACITY_V1.json逐坐标记录3×76共228个分子的位长与分母索引，并记录三个分母字符串的字节SHA和一个出现坐标。

观察值：

- 最大分子绝对值位长4951；
- 三个不同正分母的位长为4952、4956、4957；
- 因此三者形式乘积的位长上界为14865；
- 所有后续运算要求仍是原代码的规范 Fraction；规范分数约分不会增加下面所用分子/分母界。

位长只用规范十六进制字符串的字符数与首位 nibble 求得。这里没有把三个分母数值相乘，没有反求矩阵或解码隐藏特征。完整见证 pin 把观察固定到唯一原件。若未来改了一个输入字节、source或合同，本证明不能沿用。

## 4. 从共同乘子到每块原 JSON 的严格上界

令三个不同正分母为 d1,d2,d3，D=d1*d2*d3，仅作为证明中的符号。各 d 的位长分别为4952、4956、4957，故0<D<2^14865。

每个dual项lambda=n/d_i可重写N/D。由于|n|<2^4951，且 D/d_i 是另两个分母的乘积，
|N|<2^(4951+14865-min(4952,4956,4957))=2^14864。
这不需要三个分母互素，也不要求D是最小公分母。

任意有限binary32实数都能写成z/2^149，且整数|z|<2^277；正负零对应z=0。原代码先拒绝所有非有限F32，再作精确整数提升，禁止先F32相减。

一块有32个物理特征坐标、76个约束、3行输出。其更新
U_s=Lambda X_s^T。
每个U坐标是76项之和。因此可用共同分母D*2^149，且：
- numerator绝对值 <76*2^(14864+277)<2^15148；
- denominator <2^15014。

绝对candidate W_s=P_s+U_s中，P同样为有限F32。
P的共同分子绝对值<2^(277+14865)=2^15142，因此：
- candidate numerator <2^15149；
- candidate denominator <2^15014。

response C_s=U_s X_s中的每项是32项之和：
- response numerator <32*2^(15148+277)=2^15430；
- response denominator <2^15163。

每块半能量e_s=(1/2)sum_{3*32} U^2：
- half_energy numerator <96*2^(2*15148)<2^30303；
- half_energy denominator <2^(2*14865+299)=2^30029。

规范约分只能减小这些界。原Python Fraction内部交叉乘法/约分临时整数不因此被宣称<=32768bits；本段界是所表示值存在的共同分母及规范返回分数界。主要算术计数也不等于内部位运算或Python全成本。

原reply含96个candidate Fraction、228个response Fraction、1个half_energy Fraction。每个Fraction两条hex字符串的JSON固定键/引号/标点长度<=48 B，负分子再预留1 B。整数位长b最多ceil(b/4)个hex字符。除这些325个Fraction对象之外，全部矩阵括号、分隔符、固定schema、两个64字符身份、block/coordinates、三个布尔字段及末LF合计<4096 B。

因此原JSON字节数不超过：
96*(ceil(15149/4)+ceil(15014/4)+49)
+228*(ceil(15430/4)+ceil(15163/4)+49)
+(ceil(30303/4)+ceil(30029/4)+49)
+4096
= **2,503,109 B < 3,145,728 B**。

原 core 的通用 REPLY_CAP=8 MiB 不修改。新 driver 对本固定任务增加3 MiB留存准入。若实际正常返回bytes违背此固定界、但仍在原8 MiB门内，driver立即按原字节保存 REPLY_i.bound_failed.json 并停止，不调用下一块或merge；不能删掉这个反例后宣称通过。

## 5. 所有原件与总工件界

成功时唯一wire留存上限：
common4 MiB + 四packet各32 KiB + 四原reply各3 MiB + merged8 MiB
= **24.125 MiB = 25,296,896 B**。

固定界反例路径停止于当前reply，保存其最多8 MiB原文；没有merged/下一次worker。即便保守计四个3 MiB正常reply再加一份8 MiB失败原文，reply部分也不超过20 MiB，与成功的12 MiB reply+8 MiB merged相同。archive helper禁止多份bound_failed原文或它与merged同时出现，不删除partial文件。

| 归档部分 | 最大B |
|---|---:|
| 原common/packet/reply/merged，或完整失败reply | 25,296,896 |
| 四份原输入 | 2,880,097 |
| 六源/容量清单/原freeze/执行freeze实际总量 | 131,072 |
| INTENT+TRACE+STATUS | 1,048,576 |
| child.stdout+child.stderr | 131,072 |
| ARTIFACT_MANIFEST | 131,072 |
| ZIP_STORED全部头部 | 16,384 |
| 合计 | **29,635,169** |

其中源码类以实际文件总量<=128 KiB准入；容量清单与源码不是另加未计费用。TRACE门为1 MiB−64 KiB−16 KiB，STATUS64 KiB、INTENT16 KiB，合计<=1 MiB。

ZIP只用STORED、无ZIP64/extra/comment，最多32个成员，ASCII成员名<=128。local+central开销<=32*(30+46+2*128)+22=10,646 B，16 KiB预算有余量。新 archive helper 先核实际file sizes+manifest最大值+16 KiB，再逐文件流式copy和hash；不依赖压缩率。成员raw bytes从原文件原样写入，文件metadata改变会拒绝。archive close/fsync后再完整读回计算SHA，保留每成员SHA与完整归档SHA。

最终两项正常工件固定：
RESULTS_ARCHIVE.zip<=30 MiB=31,457,280 B；
OPERATOR_RESULT.json<=512 KiB=524,288 B；
合计<=30.5 MiB=31,981,568 B <32 MiB=33,554,432 B。
stdout不是大型数据通道；driver只输出<=64 KiB状态JSON并检查flush，完整数据在archive。32 MiB工件门不能被当作stdout持久化证明，外层仍需收取日志的长度/SHA/EOF。

OS拒绝写、fatal resource termination或未确认终态时，完整原件持久化不能被假定。保留已经写出的partial与失败计数，普通错误不触发重试。完整bound_failed原文保存也若失败，最终只能报告failed/不完整；不能为了凑收取上限丢弃已有raw后写通过。

## 6. 唯一实际数据链及最小代码

raw_replay_once.py没有subprocess、网络、checkpoint、NPZ、solver或RNE。只有以下原API调用：

- prepare一次；先保存并全读回common和全部四packet；
- generate四次；每份原reply全量create-only写入、关闭/fsync、读回并核完整SHA与逐字相等；
- 全部4/4后merge一次；保存merged完整原文、完整trace、源/输入before-after及状态。

每次调用先挂载空caller trace与attempted计数；返回后才记returned，通过身份/持久化门后记validated。普通异常保留部分trace、异常类型/有限errno，不返回任意原始私有路径文本。source/input读取字节在read返回后立即计入，close异常不会抹掉已返回字节。stdout与STATUS文件的保存独立尝试；任一失败不算完整通过。

合格成功要求prepare/generate/merge attempted=returned=validated分别为1/4/1，所有source/input before-after同一身份，完整4/4原merge通过、文件读回及终态记录一致。原 arithmetic 29,473*4+60,668=178,560及F32 word 20,224计数仍从冻结core trace读取。新driver新增I/O、hash与留存验证单独计；不把这些动作计数称所有Python/内部大整数操作。

四个块仍是同一child中的串行物理坐标分区，worker_processes=1、physical_network_calls=0。common保留common_unique与common_four_unicasts两种逻辑长度。一次只保存一份common不代表网络只广播一次；raw reply长度也没有通过编码变小。只能报告同进程physical-block replay，不能报告多主机/多运营商通信加速。

raw_archive.py只在外层已确认原child终态后调用。它的terminal参数是外层事实的结构化断言，不是helper自己获得了wait4。它创建一次archive，流式保留所有白名单原文件、partial与日志，生成成员清单和完整身份。不删除文件、不启动进程、不评估科学结果。archive成功与科学通过是不同字段，非零child退出也可以收取完整失败archive。

## 7. 正常路由接入与剩余准入门

使用此前成功native88相同的正常profile：
public-ml-600s-work1g-art32m-v1，
contract SHA ae67f2071ef73784efbfd9ffdff3e5a8c36cdbcda4095247412ae3c14525d1cc。
不修改profile、权限、工作目录配额或原科学门。四份输入都是已发布固定原件，下一任务最多逐项取得一次；完整大小/SHA核完再启动child。没有28 MB模型成本、无从旧UNKNOWN恢复或重放语义。

本交付完成的是科学driver、容量/来源manifest与终态archive API；已有owned-child/wait4 outer的此任务参数化及最终单文件source byte-only封装，由root接续冻结。尚无最终entry SHA，所以 NORMAL_PLAN_DRAFT_V1.json明确不可直接派发，不假称已经完成plan/execute。原science source与本新增源必须全部被最终source freeze约束；source ZIP和最终entry各<=262144 B。

固定child命令是一个解释器 -I -B raw_replay_once.py --inputs DIR --output NEW_DIR --freeze-sha256 FROZEN。output目录必须create-only，父目录由外层先创建。child要求CPython3.13.18/Linux x86_64，CPU120/125 s、AS256 MiB、FSIZE8 MiB、NOFILE64、CORE0、单核、nice>=15；实际限制读回，不符就失败，不安装依赖或换环境。内层alarm150 s只是第一道时间门；外层必须独立监视同一child的150 s deadline及<=10 s cleanup。

外层复用已审核的单Popen、pipe日志与wait4收尾：全child CPU/wall/RSS只在真实reap后填值；Popen已attempted但未拿到handle、未确认终态或清理失败，UNKNOWN及完整费用null，禁止换key/重跑。不要用新driver的RUSAGE_SELF时点当完整进程成本：其自计时明确截止最终序列化前。

root将原child.stdout/stderr分别完整存入child目录，每份<=64 KiB；closed child后调用raw_archive.pack_terminal。完整正常通过还需外层退出/日志flush/收尾/归档/after身份全部通过。外层自身、公共输入取得、解包、hash/copy/归档、正常provider成本与child算术成本分别保留，未计量的服务费用为unknown，不能说总I/O等于四输入文件size。

当前状态仍为源码准备。真实CPU、wall、RSS、原JSON实际大小、replay是否在限额内完成、4/4实际结果、多机效率及active publication均没有新结果。下一次实际准入只运行本数据链一次，不重跑原求解器、旧资格或任何模型。
