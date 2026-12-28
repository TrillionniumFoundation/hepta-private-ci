# Decoder completion join：原生协议验收与当前分支整合

## 验收结果

固定基线 `a09f6a410113eea200c5d4651d1c61d8dc7e0fea`，五份 Rust 源码经过正常 `just test -p codex-hepta-ndu --locked --offline -j 1`、scoped fix、fmt。实际 **189/189 通过，0 skipped**，包含 30 项新协议测试和 6 项原 MP1 测试。fix 未修改五份源码，fmt 仅格式化四个模块。

Root 对完整保留材料作了 293 项独立检查：原请求、四个唯一 H 任务、完整双流、字节及来源身份、前后源码、41 个格式化 hunk 的双向精确应用及测试名称。全部通过；Root 没有重跑 Rust 或旧实验。

格式化的 token 差异已复核：use 分组及排序、单表达式 match/closure 的花括号、对应逗号，以及空白。名称、字面量、运算和条件保留。此审阅遵守 test→fix→fmt 顺序，没有在 fmt 后追加同候选测试。

## 本模块的实际范围

新增代码绑定原 owner 的 AwaitOutputs、session/version、请求、conditioning、model/runtime/layout/caps，保留完整或部分 wire/canonical 输出，再核原 owner 完成确认。测试涵盖错配、失败、取消、未确定终态、部分返回、非法布局、超限、保留失败、重复确认和伪造恢复。

这些是内存中的合成协议测试。尚未调用自然多模态模型，尚未实现持久存储服务，也不能由 digest 或完成确认推断生成质量。

## 已发现并保留的失败

v4 在进入 Rust 测试前因重复 `--test-threads` 被正常 nextest 拒绝。v5 只移除作者追加的可选参数，冻结源码、正常命令路径和资源帽未变。全部旧失败与源绑定保留。

fmt 第一次 MCP 响应超时后，用原完整参数和同一个 key 对账，取得唯一任务 `1a2baa3d474-49c7-32df` 的完整 H0；没有更换 key 或重测。

Root 首轮审阅代码有三处表示处理错误：prepare 读取的 source/run 路径映射、JSON 属性顺序、以及无 hunk 的 bin 文件头计数。修正前结果和修正原因完整保留，实际候选及原生执行没有改变。

## 当前代码整合

整合目标是 `21b6343be7136ac76556500a9f2a964f0c8793a3`。其 MP1 owner/protocol 已增加完整联合选择接口，故不能将本次 a09 测试直接视为集成通过。原 bin 仍与 a09 的 348 字节原文相同；注册增量精确为两行。四个新模块保持原 namespace，任何现有 owner/lib 源码都不由旧基线覆盖。

`CURRENT_OWNER_DELTA.json` 保存两份现有 owner 文件相对基线的精确增删。新增菜单/费用与 eligibility 提取、joint 选择回调及协议分派均已复核；pending 与原确认字段没有被该差异改写。组合源码验收仍需独立完成。

## 复核文件

`ACTUAL_ORIGINAL_UTF8.json` 和 `SOURCE_ORIGINAL_UTF8.json` 保存原始 UTF-8 全文及外层 pin，成员含源码、原日志和前后快照。

`ROOT_VERIFY_BODY.js` 是只读审阅函数体，使用 load/store 注入；`HELPERS_BODY.js` 生成字节、SHA 与 lossless JSON 工具，`APPLY_PATCH_BODY.js` 定义双向补丁检查。load 数据来自上述两份原文解析及其 files 映射，缓存名与正文一致，目标 head 为上述完整值。

`ROOT_REVIEW.json`、`ROOT_REVIEW_CORRECTION.json` 和 `FORMAT_REVIEW.json` 分别保存最终检查、首轮审阅错误及格式化差异审阅。
