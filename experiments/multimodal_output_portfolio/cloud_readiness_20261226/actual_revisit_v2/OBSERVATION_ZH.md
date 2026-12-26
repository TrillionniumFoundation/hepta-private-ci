# 正式云端就绪查询

本次使用已安装 hepta-compute evaluate 的正式只读入口；没有分配实例、轮换账号或更改认证。原 CLI --timeout 表示所拟工作时限，provider 内部 readiness 调用各自有 90 秒预算。外层改为 200 秒后获得完整实际返回。

Colab 作业 1a2b180996e-d253-2dec4：exit0、返回 ready=false，blocker BOOTSTRAP_OPERATION_FAILED，查询约17.309秒。Kaggle 作业 1a2b1852a83-d253-2df62：exit0、返回 ready=false，blocker TRANSPORT_ERROR，查询约48.094秒。authenticated=false 表示本次未建立认证就绪验证，不能据此断言账号密码错误。

两次进程查询成功不代表云计算资源可用。本轮未分配 Colab/Kaggle 计算；已授权 ROG 是当前实际执行地点。原45秒截断查询仍原样保留。
