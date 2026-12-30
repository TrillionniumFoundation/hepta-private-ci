# 原 trajectory target units 兼容修复

基底：`3203dd6426d298c3fe6efedd87f31b9f3ee4725f`。这是该提交之后的新修复，不能反写为此前已通过集成。

## 发现与修复

3203 的 direct profile 定义 one-hot 数值为被选动作 raw Q24 = 2^24，其余为 0，但自行使用 `hepta.cell-head.target.one-hot-q24.v1\0` 摘要域。既有 `TrajectoryHeadSampleV1::from_bound_label` 要求原 `trajectory_head_target_units_v1()` 的 `hepta.trajectory-head.one-hot-action.q24.v1\0` 身份。故即使数值含义相同，3203 生成的 contract 仍会被真实 trajectory 入口以 `ContractMismatch` 拒绝。

本修复直接复用原函数，不修改旧 trajectory 解析器、source 校验或任何拒绝条件。已有以错误摘要创建的旧记录/统计不迁移、不重贴、不获得别名；它们仍不能在新 profile 下使用。当前没有该研究入口已部署或持有生产样本的证据。

## 新回归源码与未完成验证

新增 `codex-rs/hepta-agentd/tests/cell_head_native_trajectory.rs`。复用真正 Agentd/App Server/FinalUse 宿主夹具，让真实 Native driver 发出一次请求并完成 durable settlement，从实际 `control.native_record` 读取原记录，同时核对 opaque capture 的原 output。随后用真实 artifact owner 发布、独立选择、加载语义记录，取得实际 SharedEncoder batch 的契约，经过未经修改的 `from_native`、`TrajectoryHeadBatchV1` 和 ridge proposal。另将契约改为旧错误 units pin，要求旧解析器继续拒绝。

响应服务器、数值 head、Echo encoder 和签名密钥均为测试夹具。这项控制验证真实接口和身份兼容，不验证语言理解、用户训练授权、权重收益、完整 MCP 中间轨迹、生产模型后台或自动采用。

**Rust 尚未执行。** 当前执行环境离线；只提交源码并进行远端全文读回。测试由已有唯一 Mac 队列对合并后的精确 SHA 运行；没有提交新任务或改动 e468 冻结 checkout。没有新增 Cargo/Bazel 依赖或锁变化。原四 seed 未知云任务未重投。

本目录历史 SOURCE_SCOPE 的 implementation_commit 和源 blob 清单仍描述 4047 的原 19 项回归；本补充单独标识新的兼容控制，不用测试源码数推断通过数。后续命令顺序改为必要测试在先、最终 fix/fmt 在后；如格式化产生新源码，分别记录实际已测试 SHA 与后继 SHA，不声称后继自动通过。
