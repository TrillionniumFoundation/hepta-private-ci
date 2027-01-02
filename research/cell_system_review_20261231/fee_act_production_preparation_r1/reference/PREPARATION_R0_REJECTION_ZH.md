# ACT 生产准备 R0：原始失败与完整保管

## 1. 结论

这次 preparation-only 原任务失败，**准备资格和 ACT 生产资格均不接受**。触发提交为 `fdfff2da823549ec86fc0f7765e8daddda47caba`，原 Actions run 为 `53298011884`、attempt 1。最早错误发生在完整源码清单读取阶段，候选覆盖尚未应用；B3、Rust 构建与测试、fix、fmt、Bazel 锁阶段及 ACT/forecast 应用调用均为 0。没有重跑这个身份。

原始 artifact 已完整保管到私密 Library，并完成独立保存件复核。**保管闭合不改变原失败结论。**

## 2. 最早拒绝与准确源码类型

原 `controls/qualification_common.py` 的 `tracked_inventory` 第 122 行仅接受 `100644`、`100755` 的 blob。原完整 `git ls-tree -r -z` 有 58,207 条：58,102 个普通文件、104 个可执行文件、一个 `120000` 符号链接，零个 `160000` gitlink。它在该合法符号链接处抛出 `ValueError: ordinary complete tracked source`。

唯一例外为 `codex-rs/vendor/bubblewrap/LICENSE`，Git blob 为 `d24842f3cdcf2e447f9a7a26fa387ad63f5c4b91`。随后从不可变 Git 对象独立读回的 blob 恰为 7 字节 `COPYING`，无末尾换行；SHA256 为 `400d38e5cfee181230373a8b02d38f50271a5bf62c62410382efddb8e8b19e22`。原树清单为 9,031,132 字节，SHA256 为 `fc0c9675d948efd57b62410732c398e601dd601c04b713505a11e6bd3fc183b0`。

这里验证了原 Git 类型及链接文字，**原 checkout 的 lstat/readlink 和 inode 身份没有在拒绝前被记录**，因此不把后来的 Git 读取称作原运行中的文件系统观察。该统计属于原 f935 源码树，不使用后来生产提交的文件数量替换它。

## 3. 已发生工作与未进入的阶段

原日志与六份控制回执证明六条只读 Git 命令均已完成、退出码为 0，原进程已回收。候选覆盖在完整清单之后才会执行，本次没有到达该代码。后续正式 worker、独立正式 reader 和所有编译、格式、测试、应用阶段均未进入。没有新模型数据、拟合、随机样本或 owner 写入。

collector 的成功资格判定仍为 false，故其退出失败；其保管分支实际成功生成完整闭合失败归档，`custody_error` 为 null。原 evidence 没有伪造的 `FAILURE.json`：最早异常保存在完整原 Actions job log。缺少 worker/outer/reader 成功件正是本次前置失败的真实范围。

## 4. 两层原件与独立复核

外层 GitHub artifact 为 3,708,607 字节，SHA256 `0b9ab47a3a8415c73ca54a8a0dba4590744f2edfa7aa38969650891e8af87102`，共 6 个成员。其中原 `CLOSED_RAW.zip` 为 3,701,396 字节，SHA256 `0bfa8ccc21d8dac1f3884d0b8cae47ef558b3bf206fa478e1b28146c85c76a79`，共 93 个成员、92 个带 manifest 哈希的 payload。独立读者核对了全部 CRC、92 份 payload 的 SHA256、64 份冻结 capsule 原件、六个原控制回执及完整树清单。

第一次独立保管读者 R0 在读取 capsule 文件映射时使用了错误的数据结构假设，实际 exit 1；原失败、源码和最小差异均保留。R1 仅改为按实际 mapping 迭代并使用新的结果身份，随后实际 exit 0，耗时 1.0605217039992567 秒。R1 的 905 字节结果 SHA256 为 `d23c363e01163333978fdc5edaa935db73ff7259d1acfe79d0d68011a3a0fabb`，明确写入 `custody_review_passed=true` 和 `qualification_passed=false`。两次都只读保存件，候选执行为 0。

## 5. 后续修订边界

后续修订将另立身份，保存符号链接自身的 mode、完整文字及不跟随链接的读取身份，并对源码前后清单与完整命名空间使用一致规则。不会跳过这个源码成员、把链接目标当作链接内容，或泛化为接受未知 gitlink。原成功资格谓词、候选源码、面板、数值阈值及资源预算不因这份失败报告而变更。

本报告只公布原失败事实及保存件复核；新的修订尚未成为本次原运行的组成部分，也没有产生新的生产资格。
