# 耦合可达性：冻结资格的实际Colab回收

scientific request `pft-reachability-cpu-20261214-27970-v1`，adapter `093e55cc-fbba-4a88-9d29-ec5a37d0d118`，已正式COLLECTED，provider succeeded，官方资源释放已确认。独立CPU任务使用原冻结outer `6f3957f856ed60bb6f76827ef1bc5a7411639cb362e9ffab443217f0222adf81` 和inner `181b32e00a540557f527ed71a64a58b63934b1bfc1b8bc69fd3af3ee5e269e96`，未使用本地结果替代云计算。

原3个provider产物全部取回；ZIP22,663B，SHA256 `bbf49278bddda22103b288d28e4c7c9ba32f001eef62b199b1877a712bcceffc`，11个成员逐一核对bytes/SHA256并与冻结源、协议绑定。实际结果16,002B，SHA256 `ebd472da431830842545e01b8f4103c80aa8357d1a9886192da7325b56bff978`。

6个固定问题：4个硬边界可达、2个硬边界不可达，6个soft solve；12个cell合并顺序的分母为8个非空双分片顺序与4个空第二分片恒等，不写成12个非空双分片。独立审阅核对所有科学字段与冻结本地资格相同，只执行环境记录不同，没有重复运行solver。

云Python3.13.18，科学核心wall0.021091593秒、CPU0.020089065秒，outer0.151157541秒；控制plan28.4303秒、execute120.4095秒、inspect6.1247秒、collect25.2946秒。这里没有大模型训练、隐私或训练提速结论。

`ARTIFACT_VERIFICATION.json`记录全文件校验，`INDEPENDENT_CLOUD_REVIEW.json`记录独立复核，`execution.observations.jsonl`及`controller-job.status.json`保留实际控制回执。原ZIP及解压的科学结果、源、协议与日志保留在本目录。
