# 首次剩余 HEAD 观测

本源仅完成冻结16条中的后15条HEAD。首条P25_05的480B原返回按字节继承：HTTP200、5614967064B；旧任务因512MiB整文件GET准入界失败，历史不改。该条未保留Accept-Ranges，记为未知。其余15条捕获全部解析后的headers（含重复行和顺序）、status、实际URL、时间和错误；不读取response body、不发GET或Range、不跟随redirect、不重选或重试。

root先实际发表全部frozen_source成员并逐字回读，生成natural400.remaining-head-publication.v1收据。source_files覆盖SOURCE_MANIFEST及全部payload，descriptor严格为bytes/sha256；commit/tree是真实发表身份。程序核收据字节及字段，Git事实仍需root工具原件，不能把手写JSON当独立服务证明。

固定命令：

/usr/bin/python3.14 -I -S -B <owned_root>/frozen_source/run_head_completion.py --source <owned_root>/frozen_source --source-manifest-sha256 <frozen SHA> --publication <actual publication> --publication-sha256 <actual receipt SHA> --published-commit <actual commit> --output <owned_root>/first_observation_v1

使用handoff正常h START模板及固定key。输出存在即拒绝。child前置合作检查270s，socket15s；outer等待300s，正常工具360s，CPU100%/MemoryMax768MiB/nice15。childCPU60/65s、AS512MiB、FSIZE64MiB。常规原字32MiB，外层完整inventory最多48MiB，ZIP64MiB，预需128MiB空闲。继承IO的final controls位于常规记录计数之外；不宣称其注释中的1MiB是新执行的独立动态硬门。HTTP socket timeout不替代外层墙钟限制。

HTTP/transport错误先保全并继续固定矩阵，目的是明确剩余15条的元数据。complete_fixed_matrix不等于全部HTTP成功或Range GET就绪；长度超旧512MiB仅记录，不新增下载权限。身份/保全/代码/close/资源/封口错误fatal。actual observed与retained计数分开，不把未保全返回说成未发生。

最终成功必须同时有child0、PROCESS/OUTPUT_INDEX/actual prefix和原返回一致、outer readback、完整ZIP逐成员SHA/CRC/EOF、正常工具exit0及日志complete/durable。旧HEAD任务仍FAILED。未知只观察原job，不自动换key。源码准备仅AST/compile，不导入候选或发网络请求。

下述随机访问方案只是另立profile的设计，不在本START中执行。
