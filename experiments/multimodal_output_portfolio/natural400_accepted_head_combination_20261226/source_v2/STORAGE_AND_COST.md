# 固定工作与保全预算

这是源审用容量/计费说明，没有新实际耗时，也不保证任意机器完成。

## 工作

成功路径377个Meter包装返回：恢复10、组合367。包括两批static8、16compose、64serialize、192decode、16硬score/conditional和2actual objective。两批static actor真实调用。独立interval aggregate包含26exp、832series、1768…1818 directed divisions（按实际符号记）、27完整prefix。验证/哈希/反序列化不冒称统计每条CPU指令。

17块825327词每owner原数组6,602,616 B；C/text/image加combined四份概念参数约26.41MB，引用共享不作容量保证。每批head raw/output两组8×47808×8×2=6,119,424 B，两批12,238,848 B，另保留state/input/tape/metadata/hard bytes/score。原typed frame每次读完整字节再内容去重，不按对象id跳过。

旧image RESULT10,707,813 B和text RESULT126,762 B在两批输出后完整读取保全。旧frames为image181,348,539 B、text56,618,896 B、C247,936,649 B，仅只读而不整档复制。旧source/science哈希属于setup I/O。旧outer ZIP完整CRC由冻结root receipt继承，不谎称重新扫三个旧ZIP。新child/outer ZIP都完整逐成员SHA/EOF CRC检查。

## 资源

- work300秒；child wait420；outer admission/wait480；normal h510。
- 一核、nice15、四线程变量1，normal memory4GiB。child AS3GiB、CPU360/390秒、FSIZE2GiB、CORE0，实际getrlimit/affinity读回。
- raw cap1GiB、单frame≤67,108,863 B；原1MiB failure reserve/MAX32768 captures不变。
- 完整child ZIP2GiB、outer ZIP4GiB门；初始至少8GiB free。
- 独立新目录/固定operator key，仅一次，不换目录重试。
- 这里只有377固定包装返回、27 intervalprefix，没有千项候选。唯一snapshot序号和record-before-validation保持。
- 1GiB是有限工程预算，调用个数不等于严格字节上界；新metadata仍受原frame/index门。不得删减完整失败原件以满足cap。
- 已完成返回先保存，之后边界拒绝下一工作；保存失败仅记录已得到的prefix，不能称完整返回已持久化。
- 同步父I/O与调度非硬实时；Popen紧前检查deadline，实际outer/runtime终态权威。

## 成功与回退

完成但无改善可成功：全返回/全门/全费用保存，selected=text。执行或封存失败仍失败，即使RESULT先写过。准入必须同时核PROCESS、receipt、manifest、无FAILURE、真实exit0、完整archive。任何失败不得采用combined。

本包不重跑旧pure7/pure18/47、text/image、paired或online资格。源码物化仅AST/compile，不导入科学模块。

## v2 返回保全修订

原 v1 在 interval callback 收到完整 prefix 后先检查 deadline，再 snapshot，存在已完成值丢失窗口。v2仅移除该 callback 内 gate；下一计算入场的 `check=meter.store.gate` 保留，Store.capture仍先完整持久化当前返回。若保存自身失败，则真实失败，不能以原计划数量补齐。26 exp /377包装调用、预算与门均不变；源身份、独立v2工作目录与key重新冻结，原v1静态记录不回写、不执行。
