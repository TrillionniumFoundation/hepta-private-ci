# 作者完整源码接合审查：MCP 旧 TEST → 新 FIX/FMT

## 审查身份与原件

此为 source-author 的全文审查与保存数据接合；不假称另一 peer 已审，不代表 CI/Rust actual。root 为后续独立终审者。

原控制全文来自 `342d357a1a15a9d23ec48c708076a26decb1044f`，1,526,704 B / bcdcc69fb54322178585537230ff9535b5da956ea4581ded8f8d060b2763bf3c；97 成员全部长度/SHA 核同。原 MCP candidate 是 7c372cf31e03453721faf5d685992e9fc286d680，生产 f7c5 原树及八文件不改。

已全文读：旧 RUN_VALIDATION、I/O、process、effects、suite、workflow、README、RESOURCE；新 RUN_POSTPROCESS 与 validation_reference 全文；原 config 中完整 build guard、目标、资源和 phases；原 justfile 的 fix/fmt 接口及 setup-ci 完整原文。本包保存全部前后来源；未声称重新遍历任意上游 Rust 依赖实现。

## 原实际接合

本次正常 Library 恢复的是旧 ZIP 同一字节，未重新收 CI 或触发原 job。327 个 zip member CRC/整字哈希全部读取，35,848,324 B 解压总量；所有成员普通扁平名称、唯一、逐件不超过 16 MiB。selected 88 原件打成新参考 packet，但内件字节保持原样。

- RESULT 原 status 为 FAILED_OR_INCOMPLETE，首错是完整的 missing-JUnit Refusal，无 secondary。
- 67 条原命令均 exit0、passed、双EOF/group absence；没有 FIX/FMT。
- 原 TEST RETURN 与 RESULT.commands[52] 完全相同；stdout 0、stderr 74,477 B / 100233757b8e3138d75f1eb74a39f0807fc820d7ed81d9fb56f4906f1eb06645。
- stderr 明确原 30 tests 全 PASS。新代码绑定这些原字，不生成替代 XML。
- 五份 clean snapshot 都是同 f7 commit/tree、八个原 target pin、空 index/status/diff；原 BEFORE/AFTER_TEST 全源字节相等。
- 原 owner 的失败保留为独立旧事实，不从 TEST exit0 推成旧 gate 成功。

保存数据接合工具原 a3d420/exit0；未调用 CI/Rust/新控制器。它前后再次读取 source packet 和 ZIP 同 pin。

## 新控制实现的必要改动

新 owner 仍用原 bounded subprocess / signal / owned group / Evidence 生命周期。只变更独立 identity/schema、helper 集合和 phase path；新增 saved reference consumption；移除原 TEST/prerequisite runtime branches，原正常 FIX/FMT 参数、范围、预算不变。

四共享 helper 全字不变。旧 suite 中 JUnit 方法不改也不调用，保留原错误历史，不把它悄悄改成 optional。新的 129 行 reference helper 完整检查原 metadata/成员/返回/streams/source，并在任何 FIX 前将当前 BASE 接到原 after-TEST。其 journal 先挂当前 member 和输入 observation，随后才检查；首错返回原 owner catch。全部来源文件前后再读，同一 pin 约束。

配置原 build_inputs/changes/limits/postprocess/format 范围/tool_versions 与原 config 逐字段相等，且新 phases 严格等于原 phases[1:]。新增大参考文件读取帽 2 MiB 是具体 1,495,240 B 实际输入所需，不能误沿旧 1 MiB 后读而产生已知失败。

旧 prototype 的 pretty config 567 行仅是作者 source-only 序列化草稿；最终采用机器 JSON 单行格式，parsed value 完全相同，workflow/marker 的 config SHA 同步重绑。未运行旧稿，完整草稿/diff 保留，不改变任何数值/正常命令。

## 正常效果范围

effects 原实现先从固定 Git tree 建 tracked Rust catalog；FIX 仅同物理 MCP 子树，FMT 仅原 base Rust paths 加 BEFORE_FMT dirty。正常完整 Git status、cached/unstaged/HEAD diff、八个 targets、额外 Git before/实际 after 都保留。新增/删除/rename/mode/cross-scope 或 source guard 变化都拒绝。没有把正常 formatter 改成手动格式器，没有第二个 TEST。

原 just fix --tests 会编译/检查测试 target，仍可能正常构建其依赖；它不等于运行测试体。fixture/runtime-binary producer 从新 owner 的加载闭包和可达调用链删除，所以新过程不使用原已失效 target 的 binary 路径。

## 失败与最终接受范围

原失败/清理路径和 source after 复核保留；新原件 packet 完整写入也受共享 Evidence 帽。任一新参考错误在 normal phases 之前结束。FIX 非零不进入 FMT。最终成功需 root 同时核 job/owner exit、两 phases 完成、未丢 stream、source_after/retention 状态及允许效果，不凭状态字符串独自升级。

原最后 stdout 写失败沿 Python 非零退出与 GitHub 完整 step log 处理：即便磁盘 RESULT 曾写完成，outer exit 失败也不能接受。此 successor 沿原路径，不声称任意宿主 I/O 错误都能写成完整末尾文件。

结论：在提供这份固定原始 TEST/source 证据并满足新 owner 的正常资源/身份前件时，可独立执行原 FIX→FMT 而不重复 TEST。旧 full gate/JUnit 缺口保留，postprocessed 源码只取得实际后处理结果。
