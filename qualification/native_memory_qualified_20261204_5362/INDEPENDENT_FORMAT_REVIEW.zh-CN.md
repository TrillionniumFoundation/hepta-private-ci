# NativeMemory recovery-v2：formatter 后独立差异复核

本附录接续原只读独审（SHA256 `c7ad5baee89c71ac54d311b0352d0438e4285dabe89ce0b2a696944ad7c12231`）。仅复核单次 initial formatter 造成的四源字节差异；审阅者没有运行 formatter、编译、Clippy 或 Rust test。

固定 formatter manifest SHA256 为 `09b744b5176e68b0ee69ab8df293c17788c9e18f711e04288f5f529aadd0d9c6`；完整 formatted source tree 为 `2e77f19bed3e5a4b8c5c7d23d6ac62c1dd7e8881`。实际执行基线仍是本地 commit 80f312f6a7861fb322c48a112d1450eaa3b7c8f0，与权威 61361a05ab7e5f57e301d2472ac258a83ff66c62 同树 56200b8084bbf7c3db77c147102a39553fc69ccb，不把两个 commit 混称。

原 native initial-format-only.patch 为 49,489 bytes，SHA256 `9276e3baa5704cf3e1e999999f702ba99feb8d66cc176f581741fb73b90a556d`。只读取得该原件后，在独占临时镜像中逆向应用到已核 SHA 的 formatted 四源；逆向结果逐字节 SHA 恰好等于原 ef45d9db…审阅清单四源。没有改作者的工作区。最初尝试用本地“旧候选”作为 pre-format 原件时哈希 guard 正确拒绝，因为作者已同步 formatter；随后明确以 formatted 原件和原 patch 重建 before，未放宽任何 hash。

| 文件 | 原始 SHA256 | formatted SHA256 |
|---|---|---|
| native_turn_capture_tests.rs | a305b93ab54eaebae0492519d87de367bb475381c4642efcda5eb14bd8e6979a | a0850a6bae097b8aa7f543b403f258fd8b61863f6165e01b8e25575026d83f51 |
| native_turn_memory.rs | 8f66bf0eb0597e00d177e0cfc1b0dc627c32d1a003ac7feb9c459f9dd7d29da1 | 8ad5965552f08d6dc545339a275077a46e1c699c2f184d7b2c64d5580dcb1ba6 |
| native_turn_memory_document.rs | 38dc8d65508a868d8589a66ee5220273e224e1380d9e60da5e3b9362eaccd5c3 | 89471ce72b67bfbb89ca3e63fe297cf31caecb347a11c9d562f54a42c503188f |
| native_turn_memory_tests.rs | bf23741052a0406edec928944cd6462eeb7f3059847024134328f226ec876223 | 481d4e884c0c763c7c20a2a881065eb34ae4cb480d9ee246b5176d30b4da2677 |

此外 Cargo.lock、worker Cargo.toml、native_app_server.rs、native_app_server_tests.rs 四源 SHA 与原审阅清单完全不变。

复核了原 patch 和忽略空白/注释后的词元差异；该词元比较只是检查辅助，不冒充 Rust 解析器或行为证明。所有剩余差异均已逐类核对：

- capture_tests 只有方法链换行，非空白词元完全相同。
- memory.rs 的剩余变化只有函数实参或 struct 表达式尾部逗号；调用、比较、字符串、数字和 await 顺序不变。
- memory_document.rs 只有相同 NativeRunOutput import 的排序，以及为同一 StableId 校验闭包表达式增加等价 block；完整 64 KiB 条件、owner/revision/hash/terminal 校验均未变。
- memory_tests.rs 的剩余变化只有参数、调用实参、struct 表达式尾部逗号；没有删除或弱化断言，也没有改变 wrong-owner、citation、revoke/correction 或 append-before-bound 的区分性。

因此没有新增语义发现，原独审结论与声明边界适用于上述精确 formatted 字节。此结论并不补发 native 资格：四项新测试、实际 physical helper 新分支和 scoped Clippy 尚须实际运行。既有 Replay 授权语义也不能被本 formatter 附录扩成任意模型更新或完整源权利证明。
