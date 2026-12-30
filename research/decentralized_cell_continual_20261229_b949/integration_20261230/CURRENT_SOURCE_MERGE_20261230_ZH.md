# 当前来源合入：Bazel 原门禁与 belief 理论

本次合入保留原提交和原始结果的完整身份，不替换既有资格运行记录。

- `138b0227c140318db423bf3f9c891edee547ed9d`：固定 e468 源的真实 Bazel 更新和检查均通过，先前缓存失败及可逆恢复记录全部保留。原六阶段 Native 请求仍未确认；主机工具明确返回 `tunnel_client_not_connected`，没有据此推断原请求已经执行或失败。
- `fc44989916a2832869db235845924ad403825b2d`：main 新增的 `approximate_belief_policy_v1`、`belief_ndu_control_v2` 两个完整研究子树。已读主推导；它们属于源代码与理论记录，不计为新的实际训练或原生实验。保留统一分支已有的 NDU 原始 core、冻结控制和运行记录。
- `4cd732ef56ac0368232644aa1c06623000c1f193`：有限支持极值的 1246 项实测检查、193 个原始文件、两幅图、独立参考与全部拒绝记录已发布。完整 ZIP 的 Git blob 和去除传输换行后的 Base64 与本地逐字节相同；不是 LFS 指针。

CellHead semantic resolver 3203 源已读，但后继接线发现其 one-hot target digest 与现有 trajectory sample 契约不同；这是真实身份兼容缺口，等待复用原有 target-units 函数的后继补丁，不提前宣称普通 provider 已接通。Rust 队列固定 e468，不因新增研究文件或待测源而回填通过结果。
