# ff52 Phase/Gaussian 接线的窄范围后续验证

原完整门固定在 ead9ea966825e44946bd02c4a7321471037c35fd + 24 文件，实际 604 项通过、1 项原私密夹具测试忽略。该次源码和结果没有重写。

随后 ff52f085d221f648186fbedeae70999da33e1626 仅改变 utils/hia-native/build.rs：main 返回 Result，Phase 的 OUT_DIR 与原 archive 读取错误向上传递。本次保留该变更的全部字节，再插回已受测的 Gaussian owned 模块及链接调用。另仅补充 evidence_bits 文档：其值是最近一次观测的条件归一化因子，seed 为 1；累计历史 evidence 应另行保存各次因子的乘积。字段、getter 与数值代码不变。

## 本次实际结果

独立副本使用原 workspace、原 Cargo/Bazel 锁、Rust 1.96 和原 just test。只选原 3 项 Phase native 用例及 1 项 Gaussian 确定性重放用例；实际外层、命令均 exit 0，JUnit 4 项全部通过，没有 case failure/error/skip。nextest 显示另外 601 项未选中或忽略，不能记作执行。该四项包含独立 Phase 数值 oracle、backend/clock 身份和失败结果拒绝，以及 Gaussian seed、step、重放的 3 次实际成功调用。

测试命令总耗时 32.85519221899813 秒，其中 nextest 报告执行 0.033 秒；封套至结果出版为 38.84789270500187 秒，不能把这几个时段混成 native 成本。just fmt 与 fmt --check 均通过；格式化没有改变预期两文件字节。本次未重复 Clippy，原 604 门的 scoped fix 原日志继续保留。

HIA kernel、三个 owned helper、构建 driver、toolchain 和正式 archive/receipt 均未改，沿用原 source-bound 191 模块、2 平台固定点构建的精确原件，并在门前后核对 383 产物。本次新 HIA 编译为 0。新 24 文件有 22 件与原 604 门逐字一致，2 件是上述明确变更；完整实际源码胶囊 SHA256 为 fb12bda4c876b8dbef4b4e85256b3e78f5c7428292506d464b489a6b8e8b2404。

## 边界

这四项验证闭合了新 build.rs 与原 Phase/Gaussian 链接的组合风险，不能称为 ff52 下重新执行全部 604 项。calloc 返回 NULL 后可能触发 ud2 的故障隔离、原业务 owner 的 checkpoint/ACK/许可接纳均不由此门证明。完整原日志、JUnit、源码和 before/after guards 保留于私密原件；公开只给脱敏汇总与原件摘要。
