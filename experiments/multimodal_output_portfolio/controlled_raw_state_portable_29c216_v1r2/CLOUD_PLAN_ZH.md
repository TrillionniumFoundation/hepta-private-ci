# public600正式准备接口

唯一自包含ENTRY.py内嵌七个完整模块与逐件bytes/SHA。先create-only物化并全字读回，再执行一次固定矩阵。没有网络、package安装、模型或private inputs。

根可据已保存正式help准备：

    /home/qian-qi/.local/bin/hepta-compute plan \
      --provider colab --account qiqian --accelerator cpu \
      --timeout 600 --json \
      --request-id <actual task-owned unique request identity> \
      --source <immutable ENTRY.py path> \
      --artifact PORTABLE_RAW_STATE_V1.ORIGINALS.zip \
      --artifact PORTABLE_RAW_STATE_V1.RECEIPT.json \
      --artifact PORTABLE_RAW_STATE_V1.RESULT.json \
      --colab-resource-profile public-ml-600s-work1g-art32m-v1

这不是实际plan或run；路径由根在实际owned工作目录绑定。模板的normal/owner/plan未知字段为null，不制造成功。后续操作按正式服务实际返回，不自动adopt、切账户或绕过ownership。

provenance保留根的Colab/Kaggle discovery及CLI/plan help原件。已观察Colab qiqian authenticated/profile_binding_ready/ready=true、active_runtime_count=0；这是当时能力快照，不能当本任务已分配/启动。Kaggle三HTTP_ERROR和旧非任务所有权失败仍保留。

本新纯合成profile不是H2的ROG24file锁、12GiB evidence或9GiB cgroup移植。这里CPU/AS/disk/artifact独立限额；不以旧任务耗时保证成功。三个artifact最大31MiB，其中ZIP30MiB，RESULT/RECEIPT各0.5MiB。日志只给简短summary，完整数据在ZIP。

runtime从ENTRY所在正式source原字与内嵌模块生成before/after；最终仍需根核normal终态/两流、actual ownership、source和三artifact完整SHA、ZIP全部member读回。作者阶段0H、0候选运行。

