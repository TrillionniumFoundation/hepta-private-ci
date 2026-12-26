# MEM→Agentd 最终源码的 fix/fmt 静态复核

状态：GO，针对本次 25 个最终源码与同一 V2 实测源码的差异。没有在 fix/fmt 后重跑 Rust 或 native。

## 身份与实际资格

- 实测基线：34d1d920b9f34a1f9f912f4bc323b19be99e0ef1。
- V2 实测 manifest SHA256：5a0b4e2abc8c99c2adf11041ab89995a37a344d7c136a783fe8b22f5b607be0b。
- 最终包：FINAL_SOURCES_V1.tar.gz，112236 B；SHA256 ddcee21b12ceb98f2224710ba54a774d87a5e5e4a6c8faca28d20987649a268a。
- 最终 manifest SHA256：34a528a95f5cd6e6dcd5ffc67ddcf5b877586f1860cf4277362d2077d252a317。
- FINAL_VS_TESTED.diff：96388 B；SHA256 fe91693bd8fdb9e5362041cee0942e35b6ef32afabb1f1a5b18cb67439b4510a。
- 29 个 regular archive members，恰 25 源 + 4 份 manifest/diff/finalization；本地按每个源码的字节数、SHA256、Git blob ID 复核，通过。
- 既有定向 Neuron 5、Agentd 10，全 crate Neuron 363/0 skipped、Agentd 353/7 skipped；唯一显式 native 测试 1 passed，确认 f0 18 次。最终只是 lint/fmt 后源码，不冒称重新测试。

## 差异分类

25 文件中，16 个字节发生变化，9 个完全不变。使用保留字符串、注释和全部非空白 token 的静态差异索引 FINAL_TOKEN_DIFF_V1.json 定位变化，并直接审读涉及非排版修改的函数与模块；此辅助索引不是 Rust 解析器或编译证明。

除尾逗号、换行/缩进和 rustfmt 给 closure/match arm 表达式加等价块之外，只有两项 lint 修改：

1. hepta-neuron/src/cell_mem_journal.rs 的 checked_mem_result_input：返回 `proposal.prepared.input.clone()` 改为返回 `proposal.prepared.input`。proposal 是本函数内从原 material 解码得到的 owned 临时值；完整 require_mem_result_owner、material.proposal、mem_owner.check_commit 检查都原样在前。该值随后不再使用，返回由复制变为移动，不改变输入内容、owner/pending/receipt 或任何检查/写入路径。
2. hepta-agentd/src/intelligence_mem_test_support.rs：删除未使用的 `use codex_hepta_neuron::*;`；保留既有 `use super::*;` 和实际测试内容。没有改候选、断言、原生调用数或 fixture 数据。

生产中的 map_err closure 只把同一个 failure 调用包成尾表达式块；fixture 的 match assignment 同样只包块，没有新增语句或不同返回值。整数/字符串常量、原生命令/帧记录、deadline/currentness 检查与实际选择逻辑未改变。未增加 Box、lint 豁免或 API/codec 布局变化。

## 两处 scope-guard 捕获的 baseline 自动修改

原 just fix 真实命令 exit 0，511.02435705205426 s；外层 job 1a2a315c7d8-d253-134a9 exit 1。失败来自严格 dirty scope 守卫，发生在完整 25 源 post-fix 快照与全 tracked diff 保存之后。

Clippy 另改了 compaction_checkpoint_host.rs 的两个 PoisonError 闭包及 objective_runtime.rs 的 unused test re-export。这两条不在本片 25 路径内：已经先保留 after、真实 baseline 原件和 patch，再核对 34d 原 blob 并只恢复这两个文件。25 post-fix 字节完全保留。恢复 job 1a2a32280e7-d253-135db authoritative exit 0，重新通过 25 源、scope、全部 support/CLI/ancillary 守卫。原失败记录没有覆盖，未重复 just fix 或任何测试。

随后原 fmt job 1a2a322b207-d253-135df authoritative exit 0；内层 just fmt 0（0.5389410010538995 s），git diff --check 0。最终 scope 恰为 25 路径。

## 另一个外围失败的边界

原 native wrapper job 1a2a312a3ce-d253-1346e exit 1，是其摘要正则只接受复数 `tests run`，实际单例输出为 `1 test run`。原 just/test exit 0，原 18 次 f0 与原产物保留。独立只读 completion 验证同一 job/命令/测试名/skip counts/前序门槛/source/CLI 后首次执行既有 verify_native_v2，checker PASS，额外 Rust/native 0。不能把原 wrapper 1 改写为 0。

## 结论范围

上述等价 lint/fmt 差异可供父代理结合原 V2 资格发布；真实资格 base 仍是 34d。若父代理将本片接到另一个只改 QA 文件的 head，不因此声称在该组合 head 重跑 Rust。最终修复不增加训练、策略质量、生产安装或 RSI 证据。
