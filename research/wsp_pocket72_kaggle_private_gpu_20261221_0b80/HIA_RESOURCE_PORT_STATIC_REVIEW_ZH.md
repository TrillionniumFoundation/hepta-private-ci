# Kaggle 私有 T4 资源移植独立静审

范围：仅读 `candidate_release/private_gpu_resources.py`、已冻结 Colab `cloud_entry.py`、新 `kaggle_resources.DRAFT.py` 及 `RESOURCE_PROFILE_DIFF.txt`。未导入这些模块，未读账号或 provider，未启动 Torch/GPU/模型。此结论不关闭旧 Colab keyring 失败、费用 UNKNOWN 或任何其他作业。

## 已读最小资源差异

新 helper 将 profile 命名为 `private-kaggle-t4-process-160-v1`，科学子进程墙钟 160 秒；实例内存证据上界由 16 GiB 改为 32 GiB。后者是必须由根审批准的新资源合同，不能算成原 Colab 合同原字复用。6 GiB 进程组采样 RSS、3 GiB Torch allocator、8 GiB 可用内存及 cgroup headroom、禁止 swap、240/241 秒 CPU、两核 affinity 和 0.1 秒采样仍保留。

CUDA mask 只接受继承值 `None`、`0` 或 `0,1`，在本次自有科学子进程首次 Torch 导入前缩小为 `0`。这使 Torch 的 `device_count()==1` 条件与可能暴露多卡的 provider 合同相容；不应删除这个检查去悄悄使用多卡，也不应改写其他任务或系统环境。未知编号、UUID、空串或 MIG mask 直接拒绝是适当的保守行为。仍需实际检查所选卡名称、计算能力 7.5、容量、空闲量；mask 并不是 T4 身份证据。

上述 diff 没有改变模型算法，也没有看到单凭该 diff 就应阻断源码准备的问题。此 note 不批准科学执行；新监督器、owner/input binding 和完整终态仍需独立审阅。

## 必须在新入口实现的绑定

原 Colab `cloud_entry.py` 硬编码 `/content/`、Colab input-attestation schema、旧 event/protocol SHA 和旧 profile。Kaggle 入口必须采用明确的新身份；不能只放宽前缀而接受旧收据。`/kaggle/working` 的自有新目录、实际 input 根与 attestation 根应有确定的关系。若正式私有 dataset 从 `/kaggle/input` 挂载，应只读验完整 manifest，再复制到已声明的私有工作目录，或者明示新的只读挂载合同；不能伪称仍满足原 `inputs.parent == work.parent` 的条件。

原七个私有文件的 basename 集合、每件完整 SHA、source ZIP 的逐项 inventory、唯一 helper、有限解压和原科学 protocol 都要继续绑定。若源 pack 因必要入口移植而改变，必须保留原包并记录 diff、新 hash，不能复用旧冻结 SHA。

## 内存与监督边界

有限 cgroup 分支仍读取所有可见 ancestor 的 `memory.max/current`，检查 headroom，不写 cgroup。无有限上界时只接受已声明的 Google VM DMI + guest MemTotal + swap0 证据；Kaggle 是否暴露这些字段目前没有实际观测。不得凭 provider 名称直接补造 RAM quota，未知时应拒绝。32 GiB 是实例容量证据上界，不是给子进程的 32 GiB 硬 cgroup，也不是独占额度。

新监督器应先完成 `/proc` 能力核验，以 `Popen(start_new_session=True)` 创建自己的 PGID/SID，随后仅基于这个 Popen 所有权监督或终止后代；不能把 notebook/kernel 的现有进程组当成自己的组。子进程启动后，父进程再降低自身 AS 到 256 MiB，能避免把这个有限值传给 CUDA 子进程；还必须保留子进程对继承 AS 无限的显式检查，不能提高任何已有 hard limit。

RSS 及 CPU 是有界 `/proc` 采样，可能漏掉短暂峰值、短生命周期子进程，RSS 汇总可能重复共享页。保留实际最大采样间隔和这些限制，不能把采样6GiB叫硬上限。Torch 3 GiB fraction 只覆盖相应 allocator，不覆盖驱动或全部 GPU 分配。160 秒科学监督与 180 秒 provider 总时限的余量必须覆盖终止、同步、收据 fsync 与输出收集；`SystemExit(0)`、正常 source 未返回、resource receipt 缺失或异常终态仍应拒绝，不能只依 exit 0。

最终准入应继续要求 owned task/kernel、科学函数正常返回、资源和完整输出收据匹配、durable 终态及成功 collection/release 的独立身份；旧失败不由新的账户可用性或新成功替代。
