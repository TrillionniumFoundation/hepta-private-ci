# V8 真实绑定输入修复与实际核验

V2 源包及实际包均已完整取回，分别为 576,852 B / 5e319549677503683cf7ddba77ce4add5492c4900d34f1f73215b70e4762d670 和 534,803 B / e5bb89b6cd24b437c7660d6529bb897d303b5fe2ee81125d27c5141d471ef8bf。

## 已取得的实际结果

pinned v8-150.4.0/build.rs 读取 RUSTY_V8_SRC_BINDING_PATH；旧 SRC_BINDING_PATH 不承担该输入。两个实际 owner 均改用真实键，并拒绝冲突和空的真实 pair 输入，保留旧 marker 的拒绝规则并明确它不被上游消费。

原 guard 的纯元数据回归为 6/16，通过后的 guard 为 16/16。before 退出 1、after 退出 0，两个 stderr 均为空，42 件源文件前后保持同字节。harness 顺序启动了两个 Python 进程；guard 函数本身不派生进程，不执行 Cargo 或 native code。

唯一只读作业 desktop/1a2cbfee0af-13a23-43d6 成功，H0、完整持久输出、双 EOF；耗时 4.41842253197683 秒。git HEAD、rustc -Vv、cargo tree --locked --offline 三命令均退出 0，12 件输入前后不变。两个真实 pair 环境键当时都不存在。完整六日志 444,401 B 保留，包括 Cargo 原警告 462 B。

根侧另外完成 63 项保存记录接合：H stdout 的 hex/UTF-8 一致、结果完整 hash、12 输入与已审配置相同、原请求同字、42 输入同字、六日志 pins、实际 V8 rows、before/after 行数和退出范围。该核验不新增 Rust build/test。

## 后续门禁和精确范围

此 V2 记录证明真实 binding 键修复及对应只读输入事实；没有执行配对 archive 恢复、helper build、Rust tests 或正常 fix/fmt。14 Rust 源、13 合同、五阶段 argv、资源限制及 pair 字节身份保持原样。

根侧复读上游 main 还确认：DENO_TRYBUILD 与 DOCS_RS 由 var_os(...).is_some() 检查，空串也会改变正常 archive/build 路径。V2 guard 尚未覆盖这两个 presence 分支。后续 build/normal owner 必须在启动前拒绝两键的存在，并记录当场 presence；具体最小 V3 修复正在接续，不能把 V2 readonly 扩大为该分支已被检查。

V8_FROM_SOURCE 的 env_bool 只认可 true/1/yes，当前非空拒绝已覆盖；固定 use_custom_libcxx 特征下不扩张无关的动态 C++ 库检查。V2 实际输入记录继续有效，不回写历史结果，也不重跑已完成的三条只读命令来替代运行时新增检查。

旧 helper 的官方 sandbox 资产 404 记录仍保留。原 4/94 配对片段保持原字，运输和新 owner 的正常构建结果将分别追加。普通分支发布使用 expected-parent、非 force，并完整读回提交文件。
