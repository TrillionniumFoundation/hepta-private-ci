# v8：显式新主机运行时 epoch 的最小接线

此候选继承 v7 的原 40 项、10 个命令和 canonical v6 checkout/cache/target；未执行任何候选。
旧 actual_parent、TOOL_PLAN（97 路径、5 manifests、7 fixed inputs）、build_profile、Owner、checks、audio 与 warm_state 字节不改。
v7 的 whole-profile gate 真实失败仍是失败。新 gate 比较另一个明确授权的新 profile，未删 metadata、aliases、size 或内容 SHA。

## 实际来源

v7 H 1a2ad0c387d-d253-262d4 exit 1，0 cases / 0 commands；RESULT 1186251 B / da8f5311c56f941c02542f918df75af586a1ae64b3f268333c7c2d664ed6b4da。
本作者从固定正常 ref 的三个无损 base64 分片完整重组并核整 SHA；原 MF 120 B / d05facb159d585b633cade75329ada9e2048b517220233878c5301d0fe314b4c。
准入和收尾只报告 original_installed_compiler_profile / compiler_after，当时的两 current snapshot 没有保存，不能事后重建。
诊断 H 1a2ad1b1c9f-d253-2643a exit 0，六原件 217720 B 本作者全部读回同 pin。
两 current 原字相同：64682 B / 76838ac4a887583ed26d785d22e16ccd753a23a59ba40fd8c6b860de63116ee4。
它们是失败之后的观察，不是失败瞬间快照；只有 libc.so.6、libm.so.6 两个内容 SHA 变化，另有 42 个 metadata 叶差。
原完整 profile 64682 B / c4e9afccca1957fc0f189ffe8e6d21fc80d7883613eadfd8fadbde297934e92f 保留历史身份。

## 可审门

compiler_epoch.admit 固定六原件、完整 MF 与实际 RESULT、两 current 原字一致、同授权 H，并用全部 44 个唯一叶差重建整个新 profile。
historical_compiler 仍来自原 actual_parent，必须逐字段等于 ORIGINAL_PROFILE。新 expected 来自实际 CURRENT_PROFILE_1。
check_current 的 before / after 都调用原 snapshot；完整返回对象先保存到 RESULT.host_runtime_epoch.snapshots，再比较 expected 的全部字段。
若 snapshot 内部未返回，状态明确 returned=false/profile=null 并保存异常；不声称保存了原函数未暴露的部分 profile。
主错误保留；after 错误按原 cleanup 链保存，不替换首错。新模块没有 compiler、子进程、下载或系统库写入。
诊断六输入、v7 原 RESULT/MF/freeze 都将进入外层 source identity 首末门；当前 epoch 模块不能代替这一外层门。

## 最小差异与费用

六个原 Python 的精确差分共 20 hunks，69 增 / 23 删；新 compiler_epoch 为 147 行。
实际 Cargo/全部 40 项命令块、actual_parent 函数逐字不变。source_root 与 RESULT schema 显式变为 v8。
增加 v7 原 unit/root 到原只读观察与磁盘表；共九根，active 仍只有 canonical v6 生成域和本轮 v8 evidence。
仍为 H 1800 s、work 1680 s、收尾 1760 s、共享 Cargo 1500 s、4 GiB/CPU200、aggregate 20 GiB、active 12 GiB；不保证预算内必完成。
epoch 本体读 6 件共 217720 B 加计划（≤65536 B），44 行重建；两次 profile 仍原 2 GiB/次上限，共用原 I/O 与时间账。
完整两 current 对象写入原 RESULT、受原 8 MiB 累计 metadata 限制。原 snapshots 发生次数未增加；没有新增资格 Owner。
历史 group_absent=false 不改；当前 unknown cwd / sampled disk / 非原子观察范围不变，未证明全机无 writer。
完整 freeze/map/request 后继将绑定这些固定字节；本首批本身不可派发。全部 actual v8 结果仍为空。
