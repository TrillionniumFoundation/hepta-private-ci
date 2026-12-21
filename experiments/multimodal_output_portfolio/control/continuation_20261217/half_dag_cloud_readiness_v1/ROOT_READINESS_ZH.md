# 真实公共图核验的云端载体观察

ROG 当前 /home/qian-qi/.local/bin/hepta-compute 正常全文读取，调用固定 v14-colab-private-inputs-process-v1 bootstrap。bootstrap、runtime-files.json 和 colab_private_protocol.py 均正常完整收到；helper 的 SHA256 为 c0b0e80b5441697b507425872ba8c7ca3fc1e0751b1f682f13ffc44458a38aae，并与当前 runtime manifest 一致。普通 CLI 的闭合文件核对保持。

两次 evaluate 均在原 H job 下正常 exit0，日志完整持久化。Colab qiqian CPU 的实际响应为 authenticated=true、profile_binding_ready=true、ready=true、active_runtime_count=0、blockers为空。它表示申请资格，不保证下一次 allocation 成功。Kaggle 现有三个候选均 authenticated=false、ready=false，记录 HTTP_ERROR；没有换账号轮转或声称后续已经可用。

新私有输入路线需显式 --colab-private-inputs-v1，完整 manifest、同一认证账户与 task/intent 绑定；输入经正式 Contents 整包上传并前后核 hash。子进程 profile 为 CPU soft45/hard46秒、wall60秒、AS至多1GiB、单文件至多4MiB、NOFILE64、单核 affinity、nice至少15。16个文件以内、每个输入至多4MiB、合计至多8MiB。父进程、传输、准备和后续收集不因此受到总 CPU/内存/cgroup 限制。

本包仅为当前载体原件与正常只读资格检查，没有申请或运行本次公共图科学核验。其源码、固定数据菜单和输入 manifest 必须另行冻结后才可正常 plan/execute。所有原始 host 时间原样保存；文件所在 continuation 标签不是 host 观测时间的改写。
