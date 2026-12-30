# 两个运行层的正式范围

## A：独立保存算术

固定目录 `/home/qian-qi/HeptaRuntimeTasks/ndu-dynamic-share-gradient-arithmetic-29c21622-v1`。安装器只创建新目录、完整核全部source CRC/SHA/EOF、文件444/目录555；不调用数学。producer和saved各用独立process/key/output。

producer读取完整32MiB以内的`ALGEBRA_INPUT.json`，调用一次`dg_algebra.calculate`，保存完整结果。saved读取producer整个96MiB以内的ZIP、全部成员清单及原report/receipt，核15个成功成员和完整成功STATE/记录normal，随后一次调用`dgr_main.verify`。无上游物理调用、求根器导入或producer导入。

SOURCE_MANIFEST、ROOT_REVIEW、输入词、原件pin均须在正式normal中锁定。root flags默认false。读取器从整数/平方关系得出的结论限于该规范输入；source及运行身份由不可变包和外层实际原件联接，不由某个`passed`字段证明。H原start/status/log仍须根单独核exit0、完整durable、stdout/receipt等值及scope。模板不给这一门填true。

工作120秒，关闭最多60秒，总180秒；CPU软/硬90/120秒，AS1GiB，单文件128MiB，NOFILE64，core0，oneCPU/nice15；H timeout210、memory1536MiB、quota100%。结果payload各32MiB，source2MiB/128件/单件256KiB；归档96MiB，展开92MiB/64件。读取以64KiB块和固定文件token核EOF。成功producer最多15ZIP成员；saved保留producer每个原件而非摘要。

函数完成后也必须source-after相同、日志完整、STATE/receipt及archive关闭无错，才可能返回exit0。若STATE先写成功而后archive失败，receipt必须失败，不能仅读STATE。工作超时转关闭；关闭signal直接`os._exit(124)`，直到最后stdout仍生效。硬截止只保证已fsync的前缀；完整report/bundle可能缺失。只写own目录，绝不覆写、重试或回收别人的runtime。

## B：同次 fresh 模型导数

数学forward父始终217adea；本次fresh实际MF、profile、run与全部source-before/after必须另填。完整输入/row/W/tape/source/target-seal/预定策略不能只用父source摘要代替。fresh内部可先计算JVP与A，末尾完整saved reader才准入同次原件；A没有提前为自己签physical PASS。

预先可见policy：root ROOT；f0 U；f15 reset；f15/r U；其余Stop。每row50可达节点、3flow、48active context，一次同W reset。全部原416分支前向保留。live读取到的真实kernel/context/owner由原接口提供；本包不创建opaque refs。初始μ半半固定，源码里的`forward_source_manifest_sha256`指数学父，不能改成fresh名字后跳过父字节桥。

ROOT-alpha四方向覆盖全416分支，每方向6656物理切线tick；使用真实trace、drive、alpha、kernel权重和原式，不触发模型重前向。原deposition局部导数共同原子、F64误差和未实现的完整W JVP明确保留。shared-W只做现有投影层条件VJP；foundation塔及hardcodec不在本轮。

当前B的正式normal、worker资源、live关闭及whole物理saved-reader由peer fresh profile独立封装；本包不会给一份不可执行的假B normal或替它填写future actual。A的normal不能拿来启动B或作为B资源额度。
