# P545–P546　保留整版校验时已读的原生字节

**[已实现]** [Chain 独立分支提交](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/5f8e6b0f87a59fb907100e1cc8c6ed8196c94bd1) 为 CellVersionContentV2 增加可选的 verify_cached_buffered_controlled。既有 verify_cached 和受控读取方法默认仍只返回观察结果。新增接口沿用原截止、合作取消、累计配额和整版验证，在同一遍扫描时暂存模型与配置。只有整体检查均通过才可从返回值借用指定清单的正文。单次载荷上限取调用者配置和 16 MiB 较小者。这个限额是小模型研究时选择的边界，不涵盖整体进程内存或并发读者合计。原实现仍适用于其他路径。未更改序列化格式或授予使用权。

**[已验证]** 在 660e56dd 的独立稀疏工作树中只暂存一个 Rust 文件。GitHub 回读源码和完整 Git 树对象与本地暂存结果一致。26 包预检、工作区格式检查、目标 crate 全目标全特性严格 Clippy 均通过。六项定向测试逐一执行通过，包括整版缓存、原生 TCV1 读取、两个独立向量、回环有缓存重取、CLI 本机服务测试。早期副本因 8 份夹具缺失而无法构建测试。换到准确工作树后第一次全目标检查又发现 3 份依赖未检出。补齐相同提交的真实输入重跑通过。详见 build546.json。未运行全部库测试。

**[未解决 / 纯概念]** [来源对应文件](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/config/pon/pq128-source-correspondence-current-v2.json) 固定该文件原摘要。直接核查其 21 条记录，基线 21/21，分支 20/21。唯一差异就是本次文件。现行映射及引用它的组合记录需要新复审，未改任何既有锁或资格记录。该分支目前不可合入生产，不能把上述六项测试算作全仓 CI 通过。这项检查与 P532 另一组历史证据的匹配数无关。

## 真实交付回放

**[已验证]** 重放 [P542](../work542/READ542.md) 的三个种子、九个版本、十二次只读重开。独立程序和二进制重新构建，对应的加载器、环境和版本承诺随之变化。逐段比对正文、版本顺序、每版扫描项数和长度，模型装载后的 24 个评分完全一致。按实际成功完成的全版扫描和输出时的缓存调用核算。

|只读阶段合计|P542 两次读取|P546 暂存已验证字节|
|---|---:|---:|
|完整扫描载荷|1,604,979 B|1,604,979 B|
|随后从缓存重取的模型|1,603,287 B|0 B|
|读取的正文合计|3,208,266 B|1,604,979 B|
|向装载器提供的模型|1,603,287 B|1,603,287 B|
|12 次原生进程耗时中位数|68.86 ms|65.82 ms|
|12 次原生进程耗时最大值|92.85 ms|97.63 ms|

单次完整载荷最大 175,801 B。按接口逻辑读量减少 49.9736%，保留的内存仍需读取和导出。新读者再次按块核对返回的不可变字节。中位数取四个读操作在三个种子中的 12 个进程时间排序后中间两个数的均值。两轮构建和执行时间不同，样本少且包含进程启动、版本解码和文件写出，不能据此推断吞吐、尾延迟加速、物理磁盘读取量或跨机效果。18 次写入的累计扫描载荷仍为 2,433,176 B。

## 复核

```sh
python3 -ISB verify546.py | cmp - results546.json
python3 -ISBO verify546.py | cmp - results546.json
```

两台受管机各两种模式的结果均为 3,936 B。核对器使用同分支 P542 的原始回执。缓存第二遍调用是否存在可对比 store545c.rs 与 P542 的只读分支。核对器按对应代码路径和成功读回记录核算，未跟踪块设备。完整训练需要 P541 所列私有输入环境，使用上面的 Chain 提交、store545c.rs、挂载点 /store545c、buffer546.py。

在该 Chain 提交的完整检出中，用锁定版本复核。各测试名称在 build546.json 中，最后一个用 --test cell_provider_ready_cli 及其函数名，其他用 --lib 加完整测试名，每个都加 -- --exact --test-threads=1。

```sh
bash scripts/project-preflight.sh
cd trillionnium
cargo fmt --all -- --check
cargo clippy --offline --locked -p trnm-data-availability --all-targets --all-features -- -D warnings
```
