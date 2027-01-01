# Pocket 当前采集状态与 scorer3 环境跟进

本包只整理已经取得的元数据，没有新读账户、订单、行情 payload、标签或模型参数。完整759成员恢复见 tree b1bd918b4b7303885d88ed31805c1146b9dd15fc。

2026-12-31 23:52:27（纽约；2027-01-01 04:52:27 UTC）的实际 status 报 WAITING_FOR_NEW_MATURE_LABELS，mature_rows=0、new_mature_rows=0。稍早的 PSI HOLD 没有刷新训练数据，彼时行数为 UNKNOWN；两次观察不能混为一条零行结论。本观察本身是只读，不触发数据刷新。

同次 source-health 的最新权威报价时间仍为 2026-11-04 04:59:12.990 UTC，年龄约58天，并拒绝历史跨度、新鲜度和端点/路径覆盖。BTC 导出目录不存在，EUR 目录只见8项旧文件元数据。feed/trainer/source-health active 不证明新报价进入。canonical owner 未连接是独立注册/采用门；目前没有证据把它当作报价停止原因，真实producer/exporter原因仍待有界源码/状态定位。

scorer3 metadata v1 真实 exit1，停在系统 Python 缺 Torch distribution metadata；旧目录与stderr保留，科学为0。A15曾使用的包目录已由新只读目录检查确认不存在。另一个Torch215历史安装记录仍在，但当前入口未取得合法file_info身份，不冒当前可用环境。

已新取得一个只读现存 venv：Python3.12.3、Torch2.9.1+cpu、NumPy2.3.5。11项distribution所有RECORD列出的成员存在，91关键入口/metadata/核心共享库已哈希；未导入Torch/NumPy，未修改或重跑该环境的installer。它是新明确CPU epoch，不是A15的同一镜像，也不构成模型质量或完整OS字节闭包资格。r3新runner准备与之后科学资格分别记录；模型派发仍仅由root进行。

公开文件只含聚合、依赖身份和源码。未把含launch nonce的原工具响应写入本公开树。
