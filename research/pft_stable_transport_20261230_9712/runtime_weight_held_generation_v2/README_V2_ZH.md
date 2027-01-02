# Runtime held generation V2：失败原始字节留存修正

**状态：SOURCE_ONLY。** 原V1的61文件及原24控制保持原字节，V2另目录。没有运行控制、helper、ELF、模型或旧saved88。此修订不更改数学路由、阈值、generation、152/2032预算或最终seal.done要求。

## 已确认缺口

V1 abort 在“已知终态 + owned tree empty”时，将一次成功的磁盘文件库存标成完整raw。若stdout/stderr超cap、sink部分写失败或cleanup出错，磁盘现存前缀可以完整清点，仍可能缺少已经读到而未保存的字节。原失败路径的accepted_queries=0不受影响；错误是完整留存的口径。

## V2修正

只有两份生产候选模块变化。router把 observed_file_inventory_complete 与 stream_capture_complete 分开。raw.complete要求两者同时成立；完整stream还需finish_capture已返回、两输出EOF、三sink完整关闭、read_counts与sink字节一致、已知终态/owned-empty/完整成本，以及无capture/cleanup错误。每个sink的长度、SHA、完整flag、关闭状态，全部read_counts、I/O和错误都写入新capture证据。

wire的Sink.append与Sink.sync在任何异常后sticky置complete=false，补齐直接stdin调用的失败路径。原raw文件从不删除或覆盖。stdin原件表示预先持久化的意图，实际送入pipe的字节由既有计数单列，不能从raw完整推断每帧已执行。

正常finish也使用相同完整性谓词，并保留所有原终态、快照、来源和seal门。abort始终接受0查询。非零helper终态可能完整保存raw，但并不等于科学成功。UNKNOWN、缺EOF或缺pipe owner均不合成完整stream；inventory失败独立保留。

## 控制范围

原24控制仍是15正常返回+9预期拒绝，两个源逐字保留。新增10个独立案例覆盖完整负终态、stdout超限、stdout/stdin部分写、stdin fsync、cleanup返回错误/抛错、缺EOF、无handle UNKNOWN、库存拒绝。新增案例使用真实OS pipes、文件、Sink/PipeOwner、abort和ArtifactStore；进程终态和cleanup为明确的doubles，没有创建进程或调用真实wait4/helper。

combined入口按24再10一次执行，各阶段完整JSON、stdout、stderr及失败文件分别保存。它明确报告24+10=34，不能将新增案例藏进原24统计。任何非预期错误保留已完成前缀并停止。预算建议沿原20s+5cleanup、CPU10/15、AS256MiB、8MiB输出，由新拥有进程的launcher与Root准入执行；本包本身未执行。

## 版本和下一步

38件candidate仍构成完整worker；36件原字节不变，2件有精确8个unified hunks/10处literal差分。34个Python文件的package digest已按原canonical map计算，旧map先重建为781ec378…，新map为49075b81aaa54ed74591090d212dfc4369c3996f5021f236e8117fd93f6cf185。JSON profiles/7资产/339Hepta闭包不变。

Root须以新freeze和新digest准入，不能把V2放在旧V1标识下。官方Python路径的0777实测和受限chmod部署修复属于另一个供应层准备包；此处不放宽任何system或scientific文件检查。父目录信任、外部Rust generation authority和多主机fencing均未被此修复闭合。
