# Conditional baseline guard：一次固定有限算术资格

## 实际结论和范围

冻结的 SOURCE_ONLY 候选已经完成一次独立有限功能资格：112 次公开调用，68 个合法返回、44 个精确预期 ValueError。独立参考保存 112 行、340 个有理概率位置及 1,360 个二状态零一损失项；2,436 个原保存断言全部通过。controller 与 child 实际 exit 0，自有进程组最终 ESRCH，未发送清理信号、没有重试。

这是声明输入域上的算术、政策边界和拒绝行为检查。没有真实标签、旧 heldout、旧面板、模型、MIB1/rebind、ordinary consumer 或 Git 原生调用；B08、B09、B29没有因此闭合。

原候选 5,021 B / SHA256 31bc481cf5331ce8bb4f4ba4cd5c46387164d5091629738c1cc269d739f6527e 未改写，其 SOURCE_ONLY_CONDITIONAL_PROPOSAL 和真实性 false flags 原样保留。该字样记录冻结时的接口定位；实际资格事实另在 first_run_v1 中，不能把它改写成外部前提已认证。

## 保存的边界事实

| 保存值分类 | 数量 |
|---|---:|
| accuracy_only 切换 / 保留 | 41 / 27 |
| 两成本缺任一，cost_accounted=null | 26 |
| 完整成本下切换 / 保留 | 10 / 32 |
| 所选净下界正 / 零 / 负 | 10 / 4 / 28 |
| 准确率分支建议切换，成本分支保留 | 20 |

这些是作者固定算术输入的输出分类，不是准确率、自然样本数量或效果估计。负的净下界被完整保留，说明回退仍可能支付 screen 成本。

例如 P031 的相反动作条件优势为 1/2，两成本各 1/4；严格净门在等号处保留 baseline，并返回 -1/4。P035 的 screen 为0、switch为1/2，等号保留返回0。P043 采用合法256位最大成本分子，仍拒绝净收益切换并保留负账本；大成本不会因幅度而被悄悄截断。

## 参考与计数

reference_loss_enumeration_v1.py 不导入或调用候选，也不复写 g 公式。每个合法区间取 L、U、(2L+U)/3、(L+2U)/3、(L+U)/2，枚举两隐藏状态的加权0–1损失，再独立比较动作并按实际选择计费。端点包含保证仿射风险的区间最小值；内部点是附加算术核对。退化位置重复仍按位置数计，不能称为独立样本。

所有输入先封存，全部候选原 JSONL 封存后才初始化参考。合法成本整数最多256位，独立参考记录的最大已约分整数260位；这是运算结果位数，不是扩大输入域。44负控中的257位整数只用于预先冻结的拒绝检查。

## 时间和资源

原 tool chunk 32ecbc 实际 exit0，tool wall 0.677388783秒。监督器从专属输出创建后的计时至最后保存后观察为0.488234835秒，已记录聚合CPU0.662796秒。13个原输出共510,838 B。

固定单CPU0；父子每进程512MiB RLIMIT_AS、CPU soft10/hard12秒；子wall20秒、父30秒alarm与最终成功时间门。目录16MiB是写后验收，单文件16MiB有RLIMIT_FSIZE；不把这些措辞改成进程树总内存或物理磁盘配额。输入前后完整一致，真实父终态另外保留，未用中间passed代替。

## 有限轮次证明

FINITE_T_COVERAGE_COST_ARGUMENT_V1_ZH.md 分开以下两式。在共同历史、同信息集、可预测停止 T<=N、全局有效可预测成本上界及联合覆盖事件 C（P(C)>=1-alpha）等外部前提下：

E[Delta_T] >= E[1_C sum J_t s_t g_t] - E[sum J_t c_t] - N*alpha。

对可观察账本 Z_T=sum J_t(s_t g_t-c_t)，通用式为：

E[Delta_T] >= E[Z_T] - 2*N*alpha。

不能从第二式删掉一个 N*alpha；不能从回退中删掉 screen 成本；也不能把观察到的单次账本当成统计置信界。动作若改变未来信息或生成过程，不能把这里的共同历史比较冒称完整策略回报比较。

## 原件布局与发布分片

qualification/ 保存完整冻结源码、输入、证明、计划及实际13输出；preparation-observations/、actual-observations/ 和 outer_preparation_receipts/ 保留原始准备与工具回执。FIRST_ACTUAL_ARCHIVE_MANIFEST_V1.json 是已Library保存38成员原包的原清单。

REFERENCE_RECORDS.jsonl 原298,055 B / SHA256 6593ec5c629f349ec8250337778c23481b5f284de8361bcc053914644e85aeb1 为发布可读性按原字节拆成两个至多196,608 B片段。CHUNK_MANIFEST_V1.json 给顺序、长度、各片SHA和全SHA；ASSEMBLE_ORIGINAL_LARGE_FILES_V1.py 只验证及组装原字节，0科学调用。完整未分片原件始终保留在实际Library包，分片不改变或再生成结果。

冻结准备Library：libfile_fde3_f-997bc7c380788191b2cdd31911a937e5_8da960a3c0b48191a74898256d846263，v0。
完整首次实际Library：libfile_fde3_f-ddeef1b584008191987e28d3195344ed_8da960a3c0b48191a74898256d846263，v0，38成员，69,311 B / SHA256 466e6aad3ea2761c3646e839999c8dc8da71b52d6d514f871e4f27257f19e843。

本投影只供读取和由父代理按授权发布；未自行写入 Git，未重新运行任何资格。外层后续打包回执使用独立目录，不覆盖投影中已经固定的历史文件。
