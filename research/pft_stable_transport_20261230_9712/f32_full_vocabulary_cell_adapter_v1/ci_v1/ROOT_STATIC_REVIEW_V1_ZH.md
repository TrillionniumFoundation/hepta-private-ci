# F32 真实类型 CI：Root 准入

Root 全文审阅 workflow、完整 Python 入口、执行协议、真实类型清单和依赖闭包。269 项来源及身份核对通过；226 个源码清单总字节一致，219 个 src 文件与固定 commit 的两个完整树逐项对应，17 个 registry 版本与 checksum 对原锁一致，24 项原 patch 与选中闭包交集为空。四份 Rust candidate 字节不变。

Root 根据仓库 Python 指引移除入口中不需要的 future import，并重算冻结与交付清单；没有修改任何算法、参数或控制断言。编译使用预装 stable，记录实际版本，不声称原 Rust 1.96 完全重现。这里只有独立临时工作区的兼容性构建及九组合成测试，不能代替正式 codex-rs 的 just/Bazel 验证；正式 Cargo.toml/Cargo.lock 不变。

唯一正常 push 工作流准入：取固定源→一次 locked fetch→一次 locked/offline no-run编译→原九组 binary 一次运行。所有原日志、失败与未知终态保留。0模型、0生产owner、0H调用；未启用hia-native feature。实际完成状态须以后续Actions回执为准，当前不预写编译成功。
