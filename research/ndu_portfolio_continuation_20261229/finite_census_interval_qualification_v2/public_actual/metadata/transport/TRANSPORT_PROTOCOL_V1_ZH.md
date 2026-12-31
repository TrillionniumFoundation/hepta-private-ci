# 固定48例区间算术资格的公开运输 V1

状态：SOURCE_ONLY；本包仅准备原 V2 资格的独立一次调用，实际调用仍需 ROOT 最终门。

## 科学身份与范围

完整13件源和原 SOURCE_FREEZE_V2.json 逐字搬到 source_root。入口按原相对路径与四模块 __file__ 校验，既不改 freeze 的绝对来源字段，也不修改科学文件。V1完整11件与旧freeze放 source_history/v1，只作审阅历史，不加到 sys.path。V1完整独审、V2差分独审及身份清单一并保留。

运行固定 finite_census_interval_v2.qualify：48记录（38正/10拒）、7次110位Decimal参考，原 PROFILE_WORDS 精确二进制浮点参数、所有整数区间/迭代/工作上界不变。只有标准库；无Torch、模型、native solver、训练、媒体或科学数据集。P256指该算术的2^256固定网格。八逆检查是已知参数包含性往返，参考点值不是向外证明；payoff和随机费用拒绝不在本48例中。

## 执行和完整树终止

薄entry只写经SHA核对的5个控制payload并启动独立OS driver，不改常驻notebook kernel资源。driver设1 affinity、AS512MiB soft/hard、FSIZE2MiB；科学child再次读回相同限制后用 runpy 调原入口一次。原内部120秒，原8ab67a16 supervisor限制科学整树180秒并处理所有owned进程组，driver240秒、正式provider300秒。supervisor原实现不改。只在 complete_tree_quiescent/ECHILD 后读结果、身份和打包。

在原科学异常之后保留 child/driver 原异常及已有输出，不以次级取证错误覆盖原错误。若没有完整树静止证据，不进行artifact读取。科学passed与运输passed分别记录；总交付要求科学通过、源不变且 primary_error is None。原未完成状态不改为成功，未知请求不换key重跑。

## 8MiB完整保留与直接结果交付

QUALIFICATION.json与PARTIAL.json原文件直接作为两个artifact返回，不复制、不重打包。第三件 interval_transport.zip只装全部运输原件（含当次与V1历史源），第四件delivery_manifest.json逐项绑定来源、字节、SHA、ZIP成员与自身字节。所有ZIP_STORED成员逐字CRC/SHA复核，原文件前后不变。

固定最坏量为：科学原件4MiB＋运输原件1.5MiB＋运输ZIP2MiB＋manifest128KiB＋上传source预留256KiB＋provider stdout/stderr合计预留128KiB＝8MiB。Builder实际量测静态原件，并为10份运输观察/日志按文件名预留507904B：ENVIRONMENT及SUPERVISION_COMMAND各8KiB、CHILD_RECEIPT32KiB、其余四正常JSON/两日志/一个失败记录各64KiB；所有raw transport不得超过1.5MiB。ZIP最多256成员、ASCII名字≤512字节，header上界281622B；1.5MiB原件加header小于2MiB。实际manifest计自身；driver核完整worker树，collect后另核平台两件与上传source实际字节。超限保留原件并标失败，不裁剪证据。

普通公开Colab合同实际为 source≤262144B（base的2MiB通用门不是Colab充分条件），每artifact32MiB、平台每stream8MiB、profile最大600s、work-file1GiB。使用原profile，不修改这些cap；本任务更小的保留额度单独验收。两science日志各64KiB，外层平台输出的128KiB是合计接受门，不伪称provider硬门。AS只逐进程，不声称聚合内存cap。

如果失败早于原结果创建，保留已有日志与完整原件，不制造空结果。正式collector可据缺失artifact报告失败；不能为满足收取而重新跑科学。无外部输入，全部材料公共；正式资源/session原件另私有保存，公开只用安全生命周期投影。

首次源码组包因十份统一64KiB观察预留而超过1.5MiB原件帽，在启动科学前停止；原失败保留。V2仅收紧实际短记录的独立上限并保留10份总数，原8MiB总门与科学13源不变。
