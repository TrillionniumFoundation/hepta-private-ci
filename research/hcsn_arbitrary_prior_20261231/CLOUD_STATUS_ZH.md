# Colab 原请求状态

原请求 hcsn-f7fe-arbitrary-prior-colab-v3 已完成 PLANNED，23 个冻结输入身份核对通过，包含 17 个 Python 3.12.16 头。

执行调用与一次完全相同幂等身份的恢复调用超时；只读健康和控制器 host_list 均返回 tunnel_client_not_connected。有限检查没有发现可独立到达原服务的另一连接，未重启服务、未重复提交。

当前分配、执行、adapter job、产物回取和 owned runtime 释放均未知。机器状态见 [CLOUD_STATUS.json](CLOUD_STATUS.json)，输入见 [CLOUD_INPUT_MANIFEST_V3.json](CLOUD_INPUT_MANIFEST_V3.json)，路径对应冻结参考的逻辑 source root。

恢复原连接后，使用原 request 和 execution idempotency key 取得原 durable job，再观察、回取、核对 17 头和 fresh 字节比较、释放同一个 owned runtime。本地跨解释器通过不改变本请求状态。

随后本地工作区也离线，完整私人审计报告的 Library 上传失败；这和 Colab 原请求的状态是两项独立阻断。已发布的 GitHub 成果不受该文件上传失败影响。
