# 原生完整 Z0 的实际构建

本页补充封存 SOURCE_ONLY 文档之后发生的唯一实际构建；旧协议及其未执行状态保持原字。

固定源码包为 bcbd81d0d85b28d7113a9b4e9b649ad70b3d60f4（232927 B，SHA256 56eff6ed9f90bb5afb0ac5e30fc402125f4087c111c00d929d6eef7ffd82cb64），包含完整29成员。当前目录展示新增接口与资格代码；复现必须按该包和 SOURCE_FREEZE 取得全部精确父件，不能从任意最新父文件替代。

唯一构建 H 为 rog/1a2ca6b63d4-13a23-14a7，权威 succeeded、exit 0、完整双流 EOF。一次编译、零候选执行、零模型 forward。原8条未使用项警告保留，不改源消除警告，也未再编译。

实际编译器为已核 rustc 1.100.0（0ef1bc386），其647568字节可执行文件 SHA256 为5073422953727c9427a76b7fce03aa9404da46315e5a1e4965389512a41e8db0。完整 argv 在 build/BUILD_RECEIPT.actual.json；采用 edition2024、opt-level2、codegen-units1、crt-static 和编译期 strip=symbols。原 BUILD_PLAN 的待绑定字段是历史准备记录，不回填。

结果二进制1358928字节，SHA256 0b2fae02d66e79a35b44570ebbb1caaa6f9d79240e4dc52ec263f76d5fcb2432。readelf 未出现 INTERP 或 NEEDED，符合本次静态装载检查。编译阶段owner观测1.458780811秒，包括其准备及编译监督，不能作为纯编译性能基准。

29源、编译器、原输入容器以及两份实际输入在构建前后身份一致。构建没有运行新二进制。36条完整路径、2112步、438项检查和逐位恢复等价性仍等待单独的实际运行。生产模块导出、正常workspace测试和跨进程持久化恢复也不由本次standalone构建取得。
