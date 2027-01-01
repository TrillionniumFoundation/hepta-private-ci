# 固定 current84 门 R0：构建和枚举完成，测试尚未执行

原门实际 outer exit 1。它已经完成同源 Codex 与 hepta-infer-worker 的构建、五个完整 lib 的测试编译/枚举，以及三个完整 integration target 的编译/枚举；这些步骤均 exit 0。随后封套在启动任何测试之前，错误地将“三个 target”当作“总共三个用例”，因此主动拒绝。

真实清单包含 **1,323 项非忽略 lib 用例、2 项原有 ignored 测量，以及三个 integration target 中的 7 项用例**。两个 capture target 各包含一个主例与两个已有 retirement helper，第三个 physical continuation target 含一个主例。四个 helper 不能被删除或过滤来满足错误计数。

本次 `just test` 调用次数和实际执行测试数均为 0。两个 binary 的构建成功不构成测试通过；也不能沿用历史 797 项或 3+2 的成绩。原成功枚举已核到全部 73 项必现 lib 用例。

完整失败原件已在远端只读归档，随后按不可变版本逐块取回；144 个 archive 成员中的 143 份原件全部重新计算长度与 SHA-256，FAILURE 存在而 RESULT 不存在。原候选失败后 diff 为空，原固定上游源码前后守卫通过。私密归档保留实际环境和运维身份，公开文件不收录它们。

后继 R1 将只修封套身份校验，保留完整 7 项 binary/name 身份、原 73 必现项、五库全部非忽略用例和三完整 target。源码、锁、业务超时与筛选范围不变，可按完整源码/产物身份复用本次已构建目标。本文生成时 R1 尚未冻结或派发。
