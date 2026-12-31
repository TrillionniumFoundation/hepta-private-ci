# Verified-handle 原封存实例：公开交付 V1

本包保存 V2 源码/协议/冻结/root review、两次新 adapter 资格的公开证据、唯一实际运行的 public/seal/operator，以及独立只读审阅。Git 发布由 root 统一处理。

## 已观察结果

- 唯一 actual 正常 exit 0，31 API / 12 apply / 13 命名比较 / 10 export。
- 9 个变化 apply 直接调用原 assemble；3 个重复返回同父句柄且无 legacy 调用。
- 初态准入的 restore_state 另有 1 次 state_assembly，因此完整序列是 10 次重建。
- 完整 child：wall 6.999198671 s，CPU 6.902526 s，wait4 RSS 70568 KiB。
- 新 adapter 资格共 2 次：V1 为 7/8，V2 为 8/8。V1 的测试 KeyError、原记录身份及失败成本完整保留。
- 独立只读审阅 120/120 一致性检查通过，无新 Arena、ledger、优化器、模型、NPZ 或资格执行。

详细范围与成本见 review/HANDLE_ACTUAL_REVIEW_V1_ZH.md；机器检查见 review/HANDLE_ACTUAL_INDEPENDENT_REVIEW_V1.json。

## 原件与公开投影

实际 HANDLE_PUBLIC_RESULTS.json、HANDLE_SEAL.json、HANDLE_OPERATOR_RECEIPT.json 和列入 manifest 的 source/freeze/review 文件保持原字节。资格原 CONTROLS 包含完整 API trace，因此本包使用另命名的公开投影，明确保留其原 SHA，不冒充原始 CONTROLS。

SOURCE_REVIEW / ACTUAL_FREEZE 仍精确引用原始资格原件的字节身份。公开包不提供那些完整 trace，也不提供私有 State 或原私有输入；它们均保存在另一个完整私有包中。公开替代件和被省略原件的逐项映射见 PUBLIC_DELIVERY_MANIFEST_V1.json。

旧准备文档中的 prepared / actual_not_started 是其生成时的不可变快照。V2 freeze 的 qualification.attempts=1 是该版本的单次门，完整新 adapter 资格历史为两次。不得改写旧快照以掩盖首次失败。

## 声明边界

本实例验证可信串行、同进程、固定 parent/basis/gauge 的不可变句柄复用。9 次变化重建、消息准入和导出仍有真实成本。它没有物理网络、跨机并发、binary codec、模型 forward、权重构造或优化器实测，历史一次 strict API CPU 也不是重复配对性能比较。

公开白名单就是 manifest 的成员清单加 manifest 本身。private State、原输入、完整 API trace 和子进程私有日志均不在白名单内。文件哈希/目录清单不替代源码语义审阅；独立报告说明了实际阅读范围。

