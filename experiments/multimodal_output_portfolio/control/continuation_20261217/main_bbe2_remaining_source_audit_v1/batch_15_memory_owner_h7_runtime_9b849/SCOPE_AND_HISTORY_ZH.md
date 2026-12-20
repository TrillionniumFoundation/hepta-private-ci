# Batch15 交付执行边界与元数据记录

审计执行者：/root/promise_finalize_v3。ROOT 唯一负责 H/native/HIA/cloud/science、项目构建/测试与 Git ref 写入。

本批允许且已做：固定 Git blob 正常全文读取；原源码作为 UTF-8 数据逐段阅读；本地字节/行数/SHA-256/Git blob 身份核对；覆盖 JSON 合并；静态文本补丁及完整候选镜像；不可变 Git blob create 后正常全文 fetch 回读。

本批没有做：Rust 或 Python 项目代码运行、源代码 import/AST/compile、测试/故障注入/远端进程、模型、H 工具、profile/owner/访问控制/阈值/资源预算变更、Git tree/commit/ref 写入。没有重设 HOME、home 或 CODEX_HOME，没有新增 __future__。

SOURCE_IDENTITIES 的 50 件原文件均由固定树精确 pins 指定；正常 materialization 字节核对回执为 1f7e36 exit0。读取截断 b15r013、b15r089、b15r167 各计零，较小分段补读后共有 192 个有效段。最后逐段连续性及 50 个单独 notes 检查完成于 a75547 exit0。最终 package 的 metadata verifier 会再检查原字节与完整覆盖，不重新执行源。

元数据准备中曾有两项失败：早先 SOURCE_IDENTITIES 生成器错误把 Path 的 parent 用在错误对象上，改为明确根路径后正常完成；候选镜像第一次把完整源传为 shell 参数，exec_command 在创建进程前因 Argument list too long 拒绝，没有执行或写入。后者已改为短小的精确文本替换，cb1fee exit0 正常写出候选与 3455 字节 diff。错误历史保留，不能作为任何科学实验失败或成功。

一次 CURRENT_COVERAGE 的过长展示 61ea13 被输出截断；它只是元数据展示，没有获得源码语义信用，也没有被用作覆盖合并依据。合并器重新从完整本地 JSON 字节读取并核对其固定 Git 身份。

当前 AGENTS（ROOT 正常读取 Git blob faa57cc0db48123e1011f1eb47692cd3bbbcfc3a）要求 Rust tests 走 just test、格式化走 just fmt；Cargo 依赖变动须 repo root 的 just bazel-lock-update 与 MODULE.bazel.lock 同提交。本批候选没有依赖变动；Batch14 façade 的独立依赖变动不因此获得验证。

本地只读搜索未确认可执行的完整 Rust checkout。固定 snapshot 原件和 PROPOSED 单独存在，不能因为存有 Cargo 前置文件而宣称 workspace 可构建。ROOT 将选择正常完整 checkout 做实际 gate。

正式继承覆盖 693 的 ROOT review 是 8f04293cc36ee0c528d64a1e891d69ca924bb310，SHA-256 0812acffe9c96ce0fa40459498a21d45545394fb89582b15d94e7b562aa8295c。新增 50 的累计候选覆盖 743 在 ROOT 全文交付复核之前不晋升为正式根结论。没有全仓完成、所有 blocker 关闭、真实全模态训练成功或部署完成声明。
