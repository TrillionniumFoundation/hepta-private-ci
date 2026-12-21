# F60-01：项目指令内容的 UTF-8 字节预算

## 固定证据与问题

固定提交 9b849ab60cb26677831b3fcac409317093e9585e；生产源 codex-rs/core/src/agents_md.rs，blob 1cbbc5bfcf1f4d0af5a26661a16cce85e6bc7609；原正常测试 codex-rs/core/src/agents_md_tests.rs，blob c4c77ff2a504e960ee016a40d138aceaddd4bb34。全文阅读计入 B60，未执行。

154–191 行的内层加载器先将原始 Vec<u8> 截到 remaining，再通过 String::from_utf8_lossy 构造嵌入文本，加入结果后扣 data.len()。有损解码可能扩张 UTF-8 字节数；单纯截原字节也可能切开正常 UTF-8 字符。因而“被扣的字节”与“交给上层的 contents 字节”不同。上层在内容已经接受后再扣 contents.len() 无法阻止该次超额。

原测试 654–703、1261–1327 将限制定义为项目指令的内容字节；分隔换行在该预算之外。625–651、1331–1354 保留有损 UTF-8 兼容行为。这里没有证明整个 prompt 的全局限制，也没有证明底层 fs.read_file 在 ReadFileOptions::default 下的最大读取量。

## 最小生产方向

只修改该已读加载器内文本产生和扣账的局部顺序；不改变目录向上搜索、AGENTS 文件候选优先级、环境遍历、信任/权限、文件错误、空白过滤或原 max_bytes。

1. 保留现有有损 UTF-8 兼容策略，得到将要加入结果的 String。
2. 当 text.len() 超过 remaining 时，从不大于 remaining 的位置向前找到 UTF-8 字符边界并 truncate。仅保留能完整放入预算的字符；不输出半个字符。
3. 对实际保留的 text 做原 trim 空白判断，成功加入时扣实际 text.len()；任何分支都不能把 raw data.len() 当作 emitted text.len()。
4. 零预算、字符比剩余预算更宽和纯空白文本应沿原不加入/停止合同处理；在实现前需对照已读循环控制，避免改变后续环境顺序。

可以继续保留原字节级截断作为读取后局部工作上限，但即使保留也仍需在有损转换后约束最终 String。是否改变 I/O ReadFileOptions 另须读准确 ExecutorFileSystem 合同；不因本问题直接提高、移除或猜测底层读取限制。

最终约束应为每个已加入内容的 UTF-8 长度不超过其进入时剩余量，且全部同预算内容的 UTF-8 长度合计不超过原 cap。分隔符、host 指令或其它 prompt 元素保持原计量规则。

## 正常回归设计

拟在原 agents_md_tests.rs 的正常临时目录/执行环境 fixture 内追加有限测试；本批只给设计，未写、未执行任何用例。

- 一份合法 Unicode 指令，预算落在多字节字符内部：返回文本必须合法 UTF-8，长度不超过原预算，保留的前缀符合完整字符边界。
- 同一正常文档在边界刚好容纳完整字符时，完整字符应保留，不无故减少一个字符。
- 两个正常目录层级或环境共享预算：第一份含多字节字符，第二份只消费真实剩余字节；合计 contents.len() 不超过原 cap。
- 保留原 ASCII、0 字节、空白、搜索优先级、缺失文件、有损 UTF-8 和分隔符规则。已有无效 UTF-8 fixture 只用于普通编码兼容，不设计攻击载荷或资源耗尽复现。

意义在于直接验证公开的内容长度合同，避免只断言新 helper 的内部实现。允许利用原测试已有 fixture，不新增测试专用公共 API。

## 实施、原门与边界

本批 source postimage = 0，Cargo/lock/Bazel 变化 = 0；这是候选修复设计。真实候选需在隔离工作副本基于上述精确前像制作，并先核适用根 AGENTS。沿仓库现有 just fmt、scoped fix/Clippy 和 just test 原门执行，不能把直接 cargo test 或作者文本核对当作原 gate 通过。当前 ROOT 的其它 native 工作树不受本设计修改。

执行、原门、实际对照和 ref 发布由 ROOT 负责。本设计不承诺解决整个提示长度、模型 tokenizer 预算、媒体读取上限或 encoder/NDU 集成。
