# v6 ROG 执行协调器独立静审补充

**最终 host 源静审未发现执行链阻断。** 本结论仅适用于 20,550 B 的 `run_bounded_rog_pipeline.py`，SHA-256 `f74ff2c93060dfec708dc3f18e6efa3726f9a5133fad8f455636978d8baf6e49`，以及 `HOST_STATIC_REVIEW.json` 中另外两份 host 源。27 份科学源和 `ea3981b2…` 协议没有因此改变。本审查没有执行 host、依赖预检、模型或任何科学阶段。

## 身份与阶段闭合

执行 authority 必须绑定 `run_bounded_rog_pipeline.py`、`prepare_packet.py`、`prepare_protocol.py` 三份当前源的完整 byte/hash。driver 在导入 packet 模块与读取 stripped 模型之前核验该映射；每个科学阶段进一步绑定 Git 预注册、资源回执、协议、科学源码和输入文件。

已逐项对照 13 类 phase 的 host 输入清单与函数实际读取，未见缺文件：compile 的 fixture 经不可变对象库保留至 materialize；20 个 raw 候选和 recipe 进入 TRAIN/selection；TRAIN 合并只需已经封存的 block receipts 和完整 PMF，而完整证书仍保留在原阶段输出及对象库；支持证书块读取既有 graph/PMF；finalize 携带完整 before gzip 和全部 staging。详细清单在机器审查回执中。

固定上界为 95 个科学阶段；所有五个所选完整程序皆为 E6 时，在第 27 阶段 entropy 入口结束，不生成测试熵。其余路径不存在根据测试成绩中途缩样本、换菜单或重试的分支。原完整 checkpoint 的内容读取发生于 actual seal 之后。

## 资源、输出与失败

子进程设置 CPU soft/hard=45/46 秒、AS=1 GiB、FSIZE=4 MiB、单核 affinity 与 nice≥15，并设置 60 秒定时器。外层 `subprocess.run(timeout=65)` 覆盖子进程完整执行，弥补科学入口在最后 stdout 前取消内部 alarm 的范围。stdout/stderr 是独占普通文件。协调器另有 7200 秒总 wall、CPU 600/601 秒、AS/FSIZE 上限。

packet 的传输文件最多 16 个、合计不超过 8 MiB、单文件不超过 4 MiB；科学阶段输出 zip 也不超过 4 MiB。成功推进前必须核验真实退出码、STAGE_COMPLETE、完整输入快照、输出 zip 身份、成员集合及各成员身份。工作副本已有工件只能在 finalize 中修改 `staged/` 文件，且该修改继续受科学回滚合同约束。

资源不足、压缩包过大、超时或身份不符会使阶段未完成并停止；这些硬门不保证实际数据一定装得下或在时间内完成。本审查没有通过扩大预算、模拟成功回执或隐藏失败来认证可运行性。

两个旧 host 问题已在科学源之外修正并复核：其一，原版本仅汇总成功阶段 CPU，现分别报告 completed-science CPU 和全部已回收 children CPU，后者包含失败阶段与依赖预检，并保留失败阶段自己的 CPU 差；其二，实际执行保留原绝对解释器路径，realpath 仅作记录，避免预先解析 virtualenv 符号链接后丢失该环境的依赖。

依赖预检只导入当前所选解释器已装的 NumPy/SciPy/threadpoolctl，未安装软件；它仍须实际通过才能进入 compile。Git 逐字回读、准确 authority 和真实 ROG 依赖环境由执行方提供。本结论不宣称 Colab/Kaggle 可用、云科学已执行、科学结果有效或模型质量已经改善。
