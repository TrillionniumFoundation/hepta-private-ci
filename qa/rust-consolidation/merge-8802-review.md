# PR #8802 内容合并审查

## 合并对象与当前状态

此提交正常合并 `3f962212900842f0f554f0ccd031cfc748da94d3`，第一父提交是 `506d08c10d7e240d827b55e6dcb57d54322b7945`。使用双父合并保留两侧历史，逐组处理实际源码冲突；没有用 `ours` 策略替代 donor 内容。所有文本冲突已解决。完整逐路径决定与验证事实见同目录 `merge-8802-resolution.json`。

这个状态只表示内容合并可供真实构建审查，不表示全部产品组合或 CI blocker 已闭合。没有推送或删除远端分支；HIA 分支不在本工作树的操作范围内。

## 主要保留与接线

- Agentd 保留当前 ProductQualified、独立 authority rollback、current-owner/final-freshness、context、physical 与原始截止时间检查。显式 `SuppliedSparse` / `CommittedCell` 契约选择原 owner；声明 Cell 而缺 owner 必须拒绝，不回退。
- Cell、MEM 与固定 Sparse/MEM donor 路径接入同一 canonical runner。selected evaluation 使用真实最终候选，并继续检查现有 product qualification；未重建缺少的签名或授权。
- 独立复核发现并修复两个实际组合问题：Cell 丢失较短的已冻结截止时间；前置采集及 semantic source 曾绑定旧模板。现在真实 Cell 完成和绑定检查之后、首次决策之前，原工作线程同步核验并捕获最终策略，原 permit/File/cutoff 持续有效。
- Learning artifacts 合成当前撤销、退休恢复与 donor dataset revocation。实际 observed reader 检查 pending journal 并读取精确 receipt；ACK 依赖真实存在的记录及文件/目录同步，旧/新协议与 PFT、原始准备入口共享必要 fence。
- Neuron 的当前 generation 绑定与 donor memory/split profile 均保留；不把未接入目录当作运行功能。Worker 输出使用当前有界 collector，保留两侧输出回归。Automation、operations、AuthBus、CI 与 QA 冲突见逐路径 JSON。

## 已执行验证

- `python3 -m unittest discover -s qa/meta-network-scale -p 'test*.py'`：60 项通过，即原 53 项与 donor 7 项。单模块 46 项不等于整个发现套件。
- `python3 scripts/test_hepta_format_scope.py`：66 项通过；稀疏工作树缺失的测试材料由精确已跟踪内容补齐。
- 全部暂存 `codex-rs` 改动通过 `git diff --check`；相关 Python/TOML/JSON 静态解析与 Rust 分隔符检查完成。静态检查不等于 Rust 编译。
- 新增真实文件/独立 witness 回归验证最终请求被捕获，旧模板拒绝；prepare 不写入且保留 owner，超时不追加并释放 permit。新增 Cell 正向 owner 选择、缺 owner 拒绝、普通入口兼容、原截止拒绝、真实 Cell 与 ProductQualified 共享管线回归。这些 Rust 测试尚未执行。

## 尚未闭合的边界与必须执行的门禁

1. **Cell 与 physical 的组合契约仍不相容。** 原 donor completion 强制策略状态等于真实 checkpoint/readset；原 physical gate 强制状态等于 neural/prompt 的条件绑定。当前保留两者并拒绝不相容组合，不能声称组合部署已经成功。后续需版本化 scorer/完成绑定契约和真实 provider evidence；不能重写既有签名或删除任何 gate。
2. **原 publication append receipt 尚未到达 qualified provider。** State 接受 typed PublishedRunStart，但配置产品 provider 仍接 identity/record/context。兼容 `build_published` 不在产品调用链中。后续需给 qualified contextual API 增加原 publication facts 的类型通道，不能改走 legacy builder 绕过 ProductQualified。
3. 云端没有 `just`、`cargo`、`rustfmt`。Rust 编译、`just test`、`just fix`、`just fmt` 均待真实验证主机；不得把已添加回归记为已通过。
4. workspace 内部依赖和 rustix feature 有合并差异，当前保留已有 Bazel lock。必须执行 `just bazel-lock-update` 并检查锁文件与实际依赖一致。
5. donor 的测试 scorer 明确使用测试材料。canonical preparation 的通过不能证明 V3 产品部署、FinalUse grant 或独立生产资格已获得。
