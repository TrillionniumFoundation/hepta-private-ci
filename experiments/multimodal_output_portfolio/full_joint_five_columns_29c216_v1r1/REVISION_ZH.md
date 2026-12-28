# 五列 VJP V1R1：只修调用封装

原 V1 MF ead0bbc279a517e906c23313437ff045719b1f092512d6de0296f79bfcb08d7e 及其全部文件保留不改。独立同行报告只确认一个确定执行阻断 B01；没有实际运行或失败被伪称为已发生。

原 `call(retain, label, candidate_raw_pullback, ..., retain=retain)` 在 Python 绑定外层 `h2_calls.call` 参数时重复指定 `retain`，尚未进入被调用函数就会抛出 TypeError。R1 使用局部 closure `reverse_candidate` 捕获同一个内层 retain，外层只传原来的五个数学实参。request/return 标签、参数顺序、完整内层保全、数值公式、所有固定资格计数均不变；不修改继承的 call API。

原 257 个 payload 中仅 `source/gain_columns.py` 改动，其余 256 件逐字核同。八模块只做 AST 与 compile-only，零 import/函数/VJP/FD/native/model/H/新目标调用。原所有数学限制仍适用：这两个入口尚不是 gain 接到 NDU 的同一图；四 H provider、完整外层资源与实际准入仍另需成立。新实际 continuation 接线在独立包进行，不写回本修订。

本包仅 SOURCE_ONLY 修复。SOURCE_MANIFEST、ZIP 及 immutable blob 是源身份，不是运行准入、科学通过或安全步长证明。root 是唯一实际执行者与 tree/ref writer。
