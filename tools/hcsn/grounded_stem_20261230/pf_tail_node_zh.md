# 长静态条件扩样的桌面复核

在 [1552ebc](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/1552ebc0922fba3a1cc6492f425748f126f16d64) 首次冻结后的同一流域，以真实 Node 22.24.0 运行 [主程序](pf_tail.cjs)与[独立核算](pf_tail_verify.cjs)。[Node 原件](pf_tail_node.json)为 21263 字节，SHA-256 为 2421b09a43ef1da876905d896ed99fd5e997a74c6687708c4f53c265eaced4f4。两份程序的 --check 均通过，[核验](pf_tail_node_verify.json)另拒绝五项篡改。原 8,192 对保持原结果。新 65,536 个前缀条件平均改善 5.47178 个百分点，单条随机后缀约 5.47333。按原先选择的八个强度逐项接续后，再平均的条件证据超过 120。原有长静态首次统计仍未过 120。

64 个可能结尾是同一个前缀下的积分节点，不能按 4,194,304 个独立样本外推。对照采用同一组条件分支，方向比较仅限程序定义的过程与原按快通道参照的改善。E 值推论依赖固定过程和条件独立等[协议假设](pf_tail_protocol_zh.md)。未测真实音频、主干或独立第三方数据。
