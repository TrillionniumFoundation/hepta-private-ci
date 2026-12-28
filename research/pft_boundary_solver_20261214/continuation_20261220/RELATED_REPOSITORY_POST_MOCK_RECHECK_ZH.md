# 相关仓库固定版本再核对（20组mock之后）

核对时间：2026-12-20 23:36 America/New_York（UTC 2026-12-21 04:36）。本节是此前全组织37仓库目录与六个核心仓库审计之后的增量复核，不将仓库目录统计表述为37仓库逐文件代码审计。

| 仓库 | 当前main固定SHA | 相对前次 |
|---|---|---|
| hepta-private-ci | 7e6060e2290d126527565933ba74a50836990ed0 | 发生变化 |
| hepta-papers | 4ba80cae8f831747a7df2a07fedfd315ed1aeb5c | 未变 |
| Hepta | a2bc7dd6d479ca667098b83bc4c9fcce87e92580 | 未变 |
| hepta-runtime | 7c9ed8d93ea3e5b976375315abef3526135ece5b | 未变 |
| HeptaTorch | 3df1af44a543a2fb9960b92fc402df76340bfc44 | 发生变化 |
| Trillionnium-Chain | 59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88 | 未变 |

## hepta-private-ci

main由dd25ea192c1be82044066706d38d894f74865ee6到7e6060e2290d126527565933ba74a50836990ed0，比较包含9个提交、4个净变更文件。根代理读取了完整提交列表和四份patch：三个native terminal capture测试把实际fixture放进Tokio LocalSet，共用host把tokio::spawn改为spawn_local，使Agentd future不必在线程间移动。它是测试运行方式修复；本段差异没有新PFT、Neuron数值内核或实际训练结果。9个提交含重新对齐和合并记录，不能算作9项独立能力。

## HeptaTorch

main由30e8d649009b0b5a82dffc2c973a417fe3b89ae4到3df1af44a543a2fb9960b92fc402df76340bfc44，1个提交、18个净变更文件。根代理读取两份新旧Python binding完整内容、README中的固定测试说明、recorded-comparison、delta和runtime进度文件，并逐行比较了两份binding。

当前factory修复把zeros/ones显式dtype=None归为float32，避免整数fill推断int64以及requires_grad拒绝。已提交比较报告记载44案例：原binding28匹配/16差异，候选44匹配/0差异；88次原生会话、488帧、139552配对wire字节、484比较字段。本轮读取的是已保存比较报告，没有重新执行native或Torch，报告本身也明确native_executed=false、torch_executed=false、full_rewrite_complete=false、default_promoted=false。

必须区分factory有限改动与整个Git提交差异。整个提交还在_tensor.py接受numbers.Complex、推断complex64并去掉原scalar-only literal拒绝；_rankn.py把拒绝说明更新为支持rank0..4。测试delta只绑定两个factory方法，其before文件SHA256为665eef4b0e38aed6bf48426cb03c1c9a79e378e21c71d70f6fc13009d1a830c3；它不是前一Git main的_tensor.py（05811c222085eedcbc20232e16b47f2743fe9edfc634ed3a1eceb9b9b6ead8a5）。当前after SHA256 f077185407db276919bd7fd28c80129b6197af90c95b5812458996b1337a562e与测试delta相符。因此“仅两个方法”指该factory隔离比较，不能扩写成整个Git增量只有两方法。

完整17子系统仍未闭合，默认runtime仍3844/HTOPT067。复数构造、有限CPU/F64/AD推进是真实进展，但没有提供本研究所需完整词表KL、28列联合更新、跨节点训练和端到端质量改善的HIA执行结果。此前Hepta与Runtime容量审计仍适用，因为两仓main未变。

## 可核验范围

所有SHA和compare统计来自固定GitHub API读回。证据JSON保留六仓refs、两个compare结构、private-ci四份完整patch、HeptaTorch两binding的逐行差异与文件blob身份。二进制测试分片未在本轮重新还原，既有测试通过数按提交报告归属，不记作本轮独立执行。
