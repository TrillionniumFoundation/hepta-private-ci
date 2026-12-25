# Saved-law consumer32 固定物化器限定独立审阅
## 结论与范围
在本次完整读取范围内，未发现新的确定源码阻断。审阅仅涉及固定32项文本物化、来源绑定、create-only与费用/异常收尾；没有执行该物化器、候选Python、模型、8例资格或H，也没有宿主写入、Git tree/commit/ref操作。
固定交付索引为91a183d2f84ae74b0bb74eacec471fce3dd09ecd（4274B，SHA256 45f056a0276882936cf02dc9fef9fe69855809671f061175bf71dbebf790f5b4）。父物化器d47400df0a6cfb9407bf97558e26f600a4b9aaa3的既有实际资格不代替本后继实际运行。
本次41个不同不可变对象922432B首末全文相等，包括索引、7交付件、完整父源和32个原始payload blob。对32个payload分别取原blob全文，与bundle嵌入UTF-8原文字节逐一相等；合计415019B。原MATERIALIZATION_MAP.json的11124B文本与既有消费者冻结map逐字相等。
## 精确差分
materialize_sources.py（7ad5039ade5a5ace24098d6927be880b775309f3，14752B，SHA256 b76964abaaf8c8d3fbdfbf310982f2efaf50f97a47af04ddda5c29b218ac9dab）相对父源13622B，仅5hunk、增加27行/删除12行。已按原位置、原行逐字正向重构候选，并反向重构父源，均无模糊匹配。
变更绑定saved_source_prepare_v1、saved_execution_source_v1、saved_source_prepare_result_v1三个固定子目录与新bundle；map和单项字段集合显式核验，重复JSON key拒绝。固定32个文件名、顺序、destination、blob、bytes、SHA全部相接。
## 输入、写入与完整性
宿主输入只有物化器及SOURCE_BUNDLE.json。程序不parse/import/exec嵌入候选源，不运行模型、子进程或网络。bundle按整文件pin校验后解析；全部32原文UTF-8 bytes/SHA在建立TARGET之前核验。
每个目标以O_EXCL与O_NOFOLLOW创建，要求普通单链接文件；失败保留已产生文件，不覆盖或自动重试。写前预约剩余预算，实际部分返回计费，flush/fsync/close与原首错保存。写后立即完整读回；末尾对固定32成员再次核内容、metadata和精确目录成员集合。
原reader按预期大小和剩余预算预约，核打开前路径身份、文件描述符身份、完整EOF、首末路径/descriptor stamp和内容SHA。输出及输入的首末核查不以size或成功字段替代全字节。
Root明确授权的唯一单源写帽例外是CONDITIONAL_Q32_RESULT.json：80492B，SHA256 bdf387fe330a4ec900fe41d4b7c4182902442c10c9c15df9cc9462bc6edfab4b，blob87fe0190bb7e2bd71f3b4880df196cfcfe132162。其余每源65536B门不变；该例外同时受固定名称、完整pin和总写帽约束，不构成任意大文件许可。
## 费用与请求接合
请求固定/usr/bin/python3.14，-I -S -B，H60s/工作45s/收尾55s、128MiB/CPU100。解释器完整pin、sys.version和隔离标志仍按原合同检查；本次没有替未来环境准入预填通过。
原80读opens、256read calls、32MiB读帽，35写attempts、128write calls、2MiB写帽、8目录fsync及1MiB报告帽均不变。正常72读opens=3初始输入+32逐文件写后读回+32末读+3输入末读+2报告读回；34写opens及4目录句柄，显式os.open总110。短读按真实calls继续受256门限制。
保守读预约18,823,832B，按两轮解释器/源/bundle、两轮32目标、两报告上界及EOF余量相加，低于32MiB。正常写上界1,463,851B=415019源+1048576结果报告+256清单上界，低于2MiB。失败额外文件须消费同剩余帽，不能越界后当成功。
RESULT与MANIFEST的完整读回、原输入末读、目标精确库存及输出目录同步共同决定成功。期限或实际IO超帽仍应失败；静审不保证实际耗时/报告大小必通过。
## 边界
该报告不重新认证消费者数学/模型/runtime闭包；此前消费者外层独审另有固定报告。32文件来源相同只说明待物化文本身份，不等于新8例、3234行消费或任何科学门实际通过。
本次操作：只读Git原文、确定性JS字节/散列/差分核查、不可变报告blob及全文读回。候选执行/H/模型/AD/宿主写入/ref变更均为0。
