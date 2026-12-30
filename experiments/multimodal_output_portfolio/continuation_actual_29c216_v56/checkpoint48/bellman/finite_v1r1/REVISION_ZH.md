# DRAFT01 → v1r1 的限定修订

原DRAFT01 MF为 `bc81fddbc4a23262eb0ad5dd306219bd55a5205eef1800d3ab51b55ec5ec6da0`，原HOLD全文保留。本版本未运行任何producer、reader、reference、fixture或测试。

## 原字继承

`source/finite_control.py`、`source/finite_cases.py`、`source/finite_io.py`、`saved/reference_enumeration.py` 全字不变。原有限图、费用、固定μ、128-bit producer根、160-bit枚举根、168策略与全部16原负例均保留。两份理论/真实DS来源原文亦不改。

## 数学保存类型与注册范围

根在本工作副本先加入 `saved/verify_control.py` 的递归exact比较及新增 `saved/saved_registry.py`；RUN_FINITE只增加两个bool/Fraction别名负例，16旧项不删改。本次补全READ_SAVED对八案例固定顺序、各计数和总168的检查，及18项四元标识/base-to-mutation完整类型比较。全部检查结果与RESULT均严格typed，不接受bool充int或普通int充Fraction。

## 完整来源与实际H

READ_SAVED完整展开源ZIP，接MF/全部payload/实际安装全文/source-before/after；REQUEST接精确normal.argv和provider/host/no-retry；实际stdout与磁盘receipt语义精确对应，archive完整bytes+SHA都核。H原文以Python解析，不通过JavaScript Number；退出/流offset/size/count用type is int，EOF与成功状态用严格bool。数学RESULT不嵌metadata浮点，只保存LIFECYCLE的完整pin。

## 仅I/O侧的补充

finite_runtime只补明确记录原close/CORE/总量/ZIP帽、严格源码成员路径和byte-pin类型、全部源树无symlink/special、源MF自身完整核验、非正os.write拒绝、FILE_INDEX严格类型。CPU90/120、AS256MiB、work120/close60/absolute180、单CPU、nice15、4MiB/32MiB/4MiB均未放大。

外部installer是独立metadata工具：源码校验/AST且零import，create-only任务根和文件、完整原字读回，90+30/120自己的有限钟。所有未来normal和INPUT在delivery，原task/root尚未执行而保留；新MF不可与DRAFT01互换。完整文字diff及原字/变更清单在delivery。

## 尚未完成的事实

没有安装、H启动、数值执行或保存reader实际；尚未资格化时间、内存和最终压缩率。资源帽是失败边界，不是成功保证。H入口/源预检/输出目录创建失败可能仅有外H原日志；介质失败或硬关闭也不能保证最终ZIP形成。八合成图不等于真实DS策略训练、真实模型收益或泛化。
