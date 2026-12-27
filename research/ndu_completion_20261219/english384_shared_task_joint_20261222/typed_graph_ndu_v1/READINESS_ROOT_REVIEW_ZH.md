# 云端资源可用性检查

固定请求仅通过已有 hepta-compute evaluate 检查 qiqian 的 Colab 与 Kaggle CPU600 可用性。Root 已核原 provider 源身份、正常 evaluate 路径及两份完整 argv。请求不调用 plan/execute，不申请新科学作业。

官方检查可能进行正常数据库、锁探测和 token/quota cache 刷新；结果需要保留真实 H 退出与完整输出。ready 不是预留，busy 不等于凭据失效。安装中的运行时身份以本次实际返回为准，不把旧源码身份冒作当前运行身份。

每个 provider 只调用一次其固定 idempotency key。未知响应先按原 key/job 收取，不能换 key 重试。结果出来后才决定科学任务路由；云端执行还须解决独立的 source/runtime 绑定。
