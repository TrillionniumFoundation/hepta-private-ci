# Root 复核：旧读取失败不得删除复用后的文件句柄

当前研究分支前像 e7dd63381da0eebd38d7e287b3d963e9cf14adea 的 file_read.rs 与候选固定前像逐字相同；新 sibling 测试文件不存在。
Root 检查了根规则身份和 codex-rs、exec-server、src 的完整目录；没有更近的 AGENTS。

保留旧 Arc 后，失败清理在同一个 handles 锁内以 Arc::ptr_eq 判断当前表项身份；不同 allocation 不被旧请求删除。
检查和删除之间没有 await；旧 Arc 仍存活，避免 allocation 地址复用造成误判。原 result 直接返回，错误 kind/errno/message 不重构。
Root 全文阅读了生产前后源及新增测试，并核对 fs open/read/close、并发控制 lane 与普通 UUID stream 的调用边界。
测试使用真实 manager、真实 OS positional-read 错误、单 blocking worker 与明确握手；没有生产 test hook。
第二项回归仍要求当前失败 handle 被清理，避免把修复退化为完全不清理。

Root 独立严格应用完整 patch，两个最终文件逐字匹配，147 新增、2 删除，共149变更行。
此处发布实际生产源及两个回归源码；Rust 编译、TEST/FIX/FMT 均未运行。
当前本地没有 Rust 工具链，HeptaRuntime 正常入口仍因 request audit unavailable 在派发前拒绝；这些门保持未闭合。
恢复正常环境后按原门运行完整 codex-exec-server crate TEST→FIX→FMT→CAPTURE，不改变锁、过滤器、超时或 skip。

完整候选及调用源包：d9f369415958bf41274c416f201524be7bdccd84；898641 字节；SHA256 59a7d42dc714f722904bd047d173422020dc13523cbecb3288bff27ceeb10c56。
