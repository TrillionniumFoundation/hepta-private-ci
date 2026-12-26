# USPS 固定第二块：prep v2 实际验收

本次原唯一数据任务已闭合成功：rog/1a2b00a1a08-d253-2b1b8，request digest 0809ecbf4bc1b7d70daae78ce8da4bd57b3407a6c2528670c45a45e5282b53f1。exit 0；output_complete、output_durable、terminal_publication_confirmed 均为真；stdout 752 B、stderr 0 B，双 EOF，无 timeout 或 cancel。完整五件输出共 1,217,321 B 已通过原生 expected_version 分片取回，并逐片 SHA、全文件 SHA、EOF 核验；没有重新执行 converter、测试或模型。

## 结果与身份

八个固定纯数据案例全部按预期：2 正常返回、6 指定拒绝。实际原始 USPS 7291 行只解码一次，读取 6,579,383 B，解压返回 24,913,801 B；1,866,496 个精确分数像素、466,624 个 F64 目标。固定原行 [512,1024) 得到 512 条，IDs 4000512..4001023，零替换；相对于已冻结 8139 条已知原索引、已使用首 512 条及块内部，精确重复数 0。labels 仅保留为评分数据，不参与选择。

新 COHORT.npz 为 795,526 B / 926a700383e676fe0f00cc9d0d34758de531a33a2c173d85723db813353db939。其 4 个数组共 794,624 B；原 writer 完整读回并逐成员解析，新旧两个 NPZ 的 8 成员均完成。receipt 的 x/target/label/order pins 与 RESULT 相同；COHORT 原字节另以四个无损 base64 分片完整保存。

科学 RESULT 中 15 个 payload source 的首末 pin 完全相等，8 个原输入首末相等；52 个 named read observation 的 expected/returned 与前后 metadata 均核同。冻结 manifest、freeze、AUTH 的 pins 正确，但不把它们说成存在 18 个科学首末字段。此前支持 H 已实际完整读回全部 17 源及 AUTH；原 4 件保留，14 件 create-only；历史支持 v1 的 FileNotFound/0 writes 仍独立保存。

本次 runtime preflight 在 H 内完成：18 个固定基础文件；两轮加载文件并集各 205 项、模块 230 个、选定 map 文件 26 项，完整文件对象/模块对象/映射文件身份均相等。无 Torch 模块导入；预检只读取其固定文件 pins。/proc/maps 原始文本 SHA 前后不同，仅保留记录，不宣称原文本相等。

## 实际费用与边界

ordinary reads 52 次 / 18,698,764 B 返回；最终 stdout 记 5 次输出读回 / 1,217,321 B。Epoch：414 opens、1848 returned read calls、1,105,609,040 B returned；预约 1,151,182,704 B /2258 calls，均在原帽内；Reader 局部门与全局门保持。wall_before_RESULT 9.267701599979773 s，wall_before_stdout 9.283345540985465 s。这是数据准备耗时，不能外推 512 模型评分的硬时限。

模型调用、训练更新、反向、随机抽样均 0。程序 first_error=null、final_errors=[]；阶段和 IO cleanup 均空。此次只证明固定数据块转换与已知精确去重，full raw 早已解码；未认证所有私有训练/预训练历史、writer disjointness 或语义独立性，real_holdout_qualified 仍 false。尚未执行新 512 的 mean/keep/omit 模型评分，也没有云数值资格结论。
