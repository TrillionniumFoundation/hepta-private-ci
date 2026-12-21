# Portable ΔQ 数据诊断：独立静态审阅

## 结论与当前门

完整审阅 decompose_quality.py 的477行，未见本轮代数、字段或正常数据路径的静态阻断。主恒等式、TV界、全部288坐标、unavailable整law保留、原κ/不回退门及原选择保留，与已冻结receiver接口相容。

当前INPUT.template为concrete=false，ROOT_NORMAL与终态原字节待实际接收补齐；本peer不把它当作可运行请求。没有运行诊断、receiver、codec、模型、VJP、矩阵、solver、项目测试或H，没有修改ref。

## 1. 完整身份与读取

最终源码27776B/477行，SHA256 5f46caa6fe41d931d14123fa55c8da405b0927cad9c71c32a405152c7966353d，Git 2e0ad079a26a00c14baba17c13c056cfb3ca34f6。

按1–207、208–245、246–396、397–477全文读取，拼接内容与normal immutable create/fullfetch的完整源逐字一致。前期工作稿未冻结；本peer不将最初口头26388B身份强加给随后改动过的工作稿。最终结论以完整477行身份为准。decompose整块与前期已读块的比较，只有三个参数/身份表接口替换，剩余逐字一致。

另全文读WORK_BUDGET、INPUT.template及作者THEORY。独立用原receiver INPUT及producer ARTIFACT_MANIFEST重建32条archive/checkpoint元数据，32/32相同，canonical SHA d845ab96d950d37682698d65a69fee1be08f929166cf9ae40b97368b538d53b7。没有解包媒体或重算分数。

第一次元数据脚本错误查找本地MANIFEST.json而exit1（91264a）；目录读取定位真实ARTIFACT_MANIFEST.json后，e343f0 exit0完成身份核对。保留首次失败；原科学文件未改。

## 2. 代数与计数

每个可用坐标在同一physical leaf序上计算

\[
M=\sum_\ell p_{1,\ell}(q_{1,\ell}-q_{0,\ell}),\quad
A=\sum_\ell(p_{1,\ell}-p_{0,\ell})q_{0,\ell}.
\]

独立计算 \(Q_0=\sum p_0q_0\)、\(Q_1=\sum p_1q_1\)，精确核 \(Q_1-Q_0=M+A\)。没有混搭两个分解版本或遗漏交叉项。

各概率归一化；正、负转移质量均等于 \(TV=\frac12\sum|\Delta p|\)。减去baseline质量最小值后，得到

\[
|A|\le(\max q_0-\min q_0)TV.
\]

源码使用baseline range，未用candidate range，也未把松界替换实际门。负媒体项与负分配项分别保留；不宣称因果归因。作者D_codec标签指全部实际媒体质量变化，不仅量化误差。

每坐标四组73乘积，加range×TV一个，共293。288坐标最多84384乘积、21024次available leaf visit；72个TV向量共至多5256次leaf visit。32树有2336个四模态quality row及至多96个概率向量。代码与预算相符。

## 3. 可用性、原门与选择

整law availability是八context的AND，与rational_data.assessment及receiver quality_rows一致。任一context unavailable，则32位置全部None；不挑其余context重归一化。

每坐标重建期望，与baseline/candidate quality row和classification中的exactκ、θ0 bound、margin、deficit逐项比较。完整96位置的失败列表保留unavailable；不是只算负坐标后补装结果。三个端点均保留。

若一个context的九个Hamilton节点counts全部不变，进一步核73叶概率相同。public partition unchanged只作为诊断字段，不替代law unchanged。

原RESULT与STRUCTURE的三项选择字段一致后原样输出；没有调用choose_restoration、重排序或读heldout。无条件质量分解不被冒充为递归NDU分解。

## 4. Portable admission

根仅由实际--input的parent.parent决定，输入必须在task_root/inputs/INPUT.json。source/INPUT之外，只打开五个平面文件：

- ROOT_NORMAL.json；
- RECEIVER_MANIFEST.json；
- RECEIVER_RESULT.json；
- RATIONAL_AND_QUALITY.json；
- STRUCTURE_AND_DECISION.json。

read_pin仅在新INPUT_ROOT按basename打开，报告内旧desktop路径不传给open。全部完整大小/SHA、读前后stat身份和最终后像均核；源码通过固定INPUT的自身pin绑定。

原终态完整UTF-8 JSON内嵌INPUT，核bytes/SHA、job ID、exit0、succeeded、durable/complete/terminal publication及非timeout/cancel/retry。ROOT_NORMAL须normal=true。receiver manifest六件菜单完整，实际消费的三个result/detail文件与normal RESULT交叉绑定；receiver source/INPUT和原producer manifest SHA保留。

32身份表在源码固定canonical SHA；八baseline树来自原INPUT，24候选树及三个checkpoint来自原manifest。表仅作历史元数据，不要求云端再读32个ZIP；classification checkpoint核到对应候选表身份。

正常接收的实际针仍需ROOT绑定。本轮没有读取或批准未绑定PROCESS_DRAFT的具体运行参数。

## 5. 预算与失败出口

固定work CPU10s/wall20s、RLIMIT_CPU12/13s、alarm25s、AS/RSS512MiB；数据/输出单件4MiB、source/INPUT64KiB、两遍read16MiB、total output8MiB、最多200万检查。无内部再试或provider调用。

模板四个已填receiver文件合计1251386B，加ROOT_NORMAL≤65536B、INPUT≤65536B、source27776B，两遍最多2820468B<16MiB。它是当前pin的静态容量界，不是耗时/运行成功声明。最终INPUT仍须≤64KiB。

新建work/quality_transport_v1；正常只发布RESULT/MANIFEST，失败尽可能保存FAILURE。失败不改原科学结果，未完成坐标不被称已验证。当前Colab carrier与实际输入执行合同仍由ROOT审核。

## 6. 尚未宣称的结论

本轮为完整source、receiver接口、模板/预算、作者代数及32条身份表的静态/metadata审阅。没有重跑评分、求NDU逆解、重建native VJP/Gram或运行数据诊断。

RESULT.normal、实际checkcount、正常终态和完整输入后像只能由ROOT的唯一数据运行产生。现阶段结论是该固定源码无已知静态阻断；模板需完整真实绑定。
