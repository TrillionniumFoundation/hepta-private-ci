# 原生轨迹与 Cell 学习的组合基线

这份草稿把已分别验证的原始轨迹导出、真实 final-answer 捕获、Observer、外部持久锚、主机时钟和校准特征编码器放进同一份 Git tree，供后续实际宿主接线与编译使用。它没有启用生产训练或链上奖励。

## 精确来源

基于 #8060 `77624dfafc8e230bb1e5310eba6a98589be41c1d`，完整继承 #8055。新增 #8056、#8057、#8058、#8059 的源文件和原始验证证据。`COMPOSITION.json` 记录每个新增或覆盖路径的 Git blob。

`hepta-contracts/src/lib.rs` 采用 #8059 已含持久锚的导出；`native_app_server.rs` 保留 #8060 的真实 final-answer 捕获，仅插入 #8057 的 Unix Observer 模块与导出。没有用老的 Observer 文件覆盖新捕获实现。

## 当前证据边界

各组件已经单独执行原生验证：持久锚所属 contracts 包 185/185；时钟 9/9；Observer 5/5；编码器 8/8；轨迹导出 9/9；final-answer 10/10。各分支保存了原始输入、日志、失败尝试和 post-test 格式修整的差异。这些数字不构成此组合 tree 的集成测试结果，后续真实集成测试须绑定自己的源码清单。

普通 AppServer 的 terminal items 仍是 Summary/NotLoaded。final-answer 来自同一连接同一回合实际 ItemStarted/ItemCompleted 的显式 final phase；不得把 Summary 改名为 Full。CLI 外部采集也不得伪造这个私有能力。

## 尚须完成的工作

实际 operator Memory/lease/journal 接线、Memory 独立 current-cut 的崩溃恢复，以及实际用户来源的验证仍须各自完成。单个操作者的两个密钥不能建立独立 usefulness 证明。Chain 的 HOLD/NO_GO 与未闭合证明义务保持原状。

## 关键生命周期接收器已并入

追加 #8062 `347c9bcb9231fe3c4d4fe6bf6a881cc5300c90b3` 的4个源码与55项证据。已知 `turn/started`、`item/started`、`item/completed`、`turn/completed` 解码失败会终止原接收流；未知方法继续兼容忽略。其独立5项客户端测试和1项实际驱动测试通过，首次宏导入失败与全部原始日志同时保留。此处仍未宣称组合 tree 的训练宿主通过验证。
