# Natural400 单坐标头编辑 pilot

本 v2 候选尚未运行。v1 的首次实际恢复在任何 pilot、模型、银行调用之前失败，原 exit1 和完整归档保留；本版只修复共享恢复器的唯一快照名称选择。它将已资格的精确单行编辑器接到实际 C owner 和完整 train8。

## 唯一执行

根工作目录固定 /home/qian-qi/work/ndu-natural400-direct-head-pilot-29c21622-20261226-v2r2，源在 source，执行器在 source/execution，唯一输出为 first_pilot_v2。execution/OPERATOR_REQUEST_TEMPLATE.json 给固定正常操作器请求；发布后只填实际 commit、executor SHA 和全文回读的 publication receipt。未发布时不得提交该请求。已有输出或作业状态未知时不换名、不换 key 重跑。

外层 /usr/bin/python3.14 -I -S -B，child -I -B；四线程变量为1，原正常 HEPTA job 身份保留。完整实际 supervisor/成功门在包内，不再仅有 callable。父同步I/O及调度不是硬实时，晚 Popen 准入与 child wait 使用同一绝对期限。

原银行路径由原成功 C 的 ADMISSION 提供，仅 train8 语义数据可进入本片。准备阶段只读 binding/ADMISSION 元数据，没有读银行或恢复 C 数组。恢复器的全science文件hash可能读不解码的eval字节，此范围明确保留。

## 固定科学顺序

1. 复用 stage343 恢复器的其余原字，并精确采用 3da2a274 中单行 snapshot 全名匹配修补，严格准入原47源/实际成功控制/原档身份，恢复原17块825327词、kernel和原C静态B；不重做初始化，不重新密封旧Tree。
2. 第一批新 static8 真实生成32产物后，才通过原 Bank 的活Tree门读取32训练目标。原readout、payload、exact gross须一致；CE/NDU原字相等单列，同时采用预定1e-12绝对门。原B不被新值替换。
3. 只取 row0/index8/image792（y8,x8,c0）原目标，17维实特征含bias，盒±4、单位度量、inner guard1/1024。一次精确QP，无坐标/步长/超参搜索。
4. 若closed-inner不可行则完整记录并拒绝；不推全头或原open-cell不可行。否则合法新owner仅17词可变。
5. 第二批新 static8 真实生成32产物并评分全8。state/readout及未选参数词不变；除image792以外的内容不变。仅当所选像素实际命中、8行CE比第一批严格增加超过1e-12、且不低于固定B时接受。
6. 共享头可使其他行退化。全部8行质量/费用/原值都保留；没有逐行Pareto要求，也不将单行QP当作8行共同可行。

## 成功与失败

真实每次返回先保存完整typed frame后再断言；原始树、参数、目标、payload、QP、分支决策及未选owner均保留。末尾回读全部major returns。原4096位Fraction记录门不放宽；若返回超界，保留真实失败，不改门重算。

accepted=false可以是完整正常负结果。任何过程/计数/存储/封口/原档失败都禁止采用新owner；同时独立尝试meter封口、store关闭、PROCESS、清单/ZIP、回执。正常h实际exit0与完整日志仍由根最后检查。

stdlib成功门核完整SOURCE/ADMISSION/PROCESS/manifest/receipt/环境/真实计数，再核新child ZIP全部成员SHA与EOF CRC，并从保留F64词独立重算CE接受条件。它不重新调用硬模型，不能代替实际compose/score返回的证据。

## 收费及范围

正常路径为16实际样本、64模态head、64产物、抽象static工作240。每行费15/2000+1/1024+visible_samples/2^24。QP、恢复、hash、codec、记录和原档费用另有真实计数或wall/CPU/bytes，没有免费训练主张。

仅旧已暴露train8；无eval语义读取，无确认集，无foundation、dynamic、QVI tick、C0、VJP或旧资格重放。这里只试一个静态头编辑，不声称query/动态收益、全头最优或泛化。后续owner使用需外层全成功门和根实际验收。

## 继承身份例外

39 个继承文件中 38 个仍逐字相同；只有 natural400_frozen_c.py 采用明确的上游选择器修订。全部 pilot Python、两批 static8、固定单 QP、原 C binding、阈值、预算和成功门不变。RECOVERY_REVISION.json 保存原 source/actual failure 身份。6 组/11 次纯名称资格由根独立首跑及验收，本文不把待验记录写成已通过。

本次冻结前另保留未执行的 v2 元数据稿：其协议 schema 曾与原 runner 的固定 v1 准入不符。现仅恢复原 schema，并以独立修订记录标识 v2；没有修改任何 Python 或科学字段。参见 PREFREEZE_METADATA_REPAIR.json。
