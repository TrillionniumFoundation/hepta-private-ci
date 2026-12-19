# ROOT：原件接收、Prompt补丁和HIA当前能力的核对

## 本轮实际完成的工作

研究分支的Prompt清理补丁已提交为fc46c116600bc1e40e1c3308d6c57624887a4213，父提交438c7fc660d24a3487bf0b822e180a5695b70abf。
两个Rust源和合同实际入树；原审核DELIVERY中candidate_applied=false是当时的快照。本记录补充后续应用事实，不重写原件。
ROOT审阅记录a5b44f96623ece34e791da04567e5687d6412298保存精确前像、三处patch正反一致、真实持久owner/drop/reopen测试和语义范围。
这一补丁实际工程验收尚未完成；固定fc46的完整Agentd工程门已由be456d9c提交触发run50406283311，后续ca42 V3源码门由fce2477460触发run50410430082。既有排队/运行状态单独归档，本补充不把新队列当测试成功。

## 普通Mac runtime接收核对

本地executor离线后，使用已配置的Mac正常H接口运行ROOT自写的15行纯数据检查器。
输入均为已经取得的Git文本；只执行UTF8长度、SHA256和Git blob SHA1计算，没有候选源码import、AST、模型、decoder或候选程序执行，没有HTTP请求。
检查器从stdin最多读1048576字节，最多96条字符串记录；未读取或写入payload文件。运行命令为/usr/bin/python3 -I -S -B -u -c，正常H超时60秒、nice15。
Mac正常后端报告detached且systemd不可用；这里不宣称使用了Linux systemd内存或CPU限额。实际Python版本为3.9.6。

第一任务1a28b4dc0a5-774e-66e8，输入613015字节，完整输出15153字节，成功0、无stderr、无超时、输出完整且已持久化。
36项全部匹配：14件private-ci原生产源码、8件附加审阅/补丁文件和14件Hepta当前主线源码。
第二任务1a28b58568a-774e-6710，输入811409字节，完整输出3415字节，成功0、无stderr、无超时、输出完整且已持久化。
8项全部匹配：HIA当前能力报告、账本、正常Git观察、形式化依赖修复候选与精确patch、两个完整decoded CI原日志。
两个正常H read的stdout bytes_hex均按原字节复原并与text相同，offset/next_offset/size/eof核对完整。
所有原H JSON保持原文本，尤其request_fingerprint等大整数没有经过JavaScript重序列化。

## 阅读与证明范围

子审阅者完整语义阅读的private-ci14件为203712字节/5414行；Hepta14件为255182字节/4812行。
ROOT独立接收了这些原件并核对其身份，完整阅读两份报告和Prompt补丁/新测试/关键调用路径；ROOT没有把独立哈希校验写成自己也全文语义阅读全部28件。
固定private-ci基线为430f7da79585611adc14e192c1c349aa822f37ee，Hepta为a4a87186313f4fbc180702b8977ea5827d979536；均不称为无限期最新main。
本轮不关闭全仓逐行语义审计、真实encoder生产挂载、四decoder或自然任务效用提升等剩余项。

## HIA当前结论及候选边界

当前HIA真实具备整数、循环、调用、字节存储、所有权/借用检查和直接机器码后端。旧有限scalar-leaf资格域不能外推为语言没有循环。
已全文阅读的primitive/类型/VM/native闭集尚无原生浮点张量、AD或GPU/NPU后端；宿主Torch文本服务不是这些能力的替代证明。
当前两个整体CI门分别记录native两个60秒worker timeout、formal首次import前缺jsonschema；此前通过的命名步骤与独立selected-proof成功仍保留。
形式化YAML候选只把已有精确版本jsonschema前移到首次使用前；两处替换正反一致。它仅保存在private-ci审阅目录，没有修改Hepta任何branch或触发其工作流。
本轮没有执行两个失败CI的重跑，也未取得它们全部artifact ZIP，故不作CRC或全产物复算声明。
