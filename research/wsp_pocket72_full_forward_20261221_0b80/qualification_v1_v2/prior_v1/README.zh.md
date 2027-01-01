# Pocket72 完整前向 v1：安装元数据前置条件失败

本事件没有运行神经网络。唯一原请求 `wsp0b80-pocket72-full-forward-v1`，H job `1a29c8938a8-d253-8765`，最终为 `failed / exit 1`，非超时、非取消；完整 stdout 2687 B、stderr 0 B 已封存。

冻结源码在 CPU 准备阶段通过原 resident 配置和 bootstrap 检查，随后以通用私有文件规则读取安装包 METADATA 时触发 `PINNED_FILE_OWNER_MODE`。此时尚未执行资源准入、取得 lease、加载 Torch、加载模型或进行 encoder / PRICE / ACT 前向。因此这个失败不能归因为内存不足，也不是模型准确率或数值质量结论。

获准后只对冻结的五个 METADATA 路径开展一次独立只读调查，H job `1a29c8d5ddf-d253-87d2`，`succeeded / exit 0`。五文件均为 regular、uid/gid 1000、nlink 1、权限 `0664`；长度与原完整 SHA 全部匹配。旧通用检查中的禁止组写条件单独不满足。该调查没有 chmod、包导入、资源重探、GPU、模型或 lease 操作，读取总量为 96,067 B。

这项事实只支持针对五个精确安装元数据路径、实际 stat 和原 SHA 的专用读取合同。它不支持放宽模型、guard、源码、私有输入的通用规则，也不证明整个 wheel 的内容身份。后续 v2 为独立审阅事件，原 v1 始终保留失败。

## 完整档案

`Hepta_Pocket72_PreGPU_Failure_And_Metadata_Diagnosis_20261221_0b80.private.zip`：579,497 B，SHA256 `231a83f528ac339856ded4297512425bdf27916e240e84e27dbbbc4e4fa1e311`。88 个成员均已逐字校验；包含 v1 冻结源、协议、完整原请求/回执、失败输出、五文件调查，以及固定三条开发样本的 36 个保存输入/参考张量。没有 643 MB base 模型。

原始 saved72 的依赖通过 archive 中的 `DEPENDENCIES.json` 绑定。新档案未再次上传 Library：当前容量不足，使用持久本地和私有 Git 保存，不删除用户旧文件。

## 计数边界

v1 终末记录的父进程加已回收子进程 CPU 快照为 0.201149578 s，墙钟快照为 0.214548564 s；它们位于 terminal 输出之前，不冒充完整解释器退出计时。模型 loader、constructor、child restore、full-model、observer 计数全部为 0。独立 metadata 调查 CPU 快照 0.014841663 s、主段墙钟 0.0012558717280626297 s，与 v1 计数分列。

旧 552 尾部重放的 CPU / NOOP 失败、新 WATCH226 的他方 evaluation-only 结果均不由本事件改写。没有新训练、调参、参数补丁、交易或生产采纳。
