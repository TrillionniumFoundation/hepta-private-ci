# Gen3 完整原始参数冷读与全部祖先撤回

状态：PRETEST，尚无 gen3 实际冷读取证。

新增 `load_current_continued_readout` 只接受原 sole owner 的完整第三代 registry 与已完成独立 floor。原三份 full manifests 逐项匹配实际 enrolled ID/producer；通过原 `ArtifactOwnerCurrentReaderV1` 从独立 retained signed floor 读取 CURRENT，再以同一真实 snapshot receipt 分别加载 root、gen2、gen3 的完整 payload。gen3 内保存的 parent Artifact 与实际已发布 gen2 bytes 必须全等，root 参数和完整 manifest chain 也全等。

完整解码后再次核真实 CURRENT、全部祖先 Dataset withdrawal/eligibility，最后再次读取当前 head/trust/witness 与真实时钟。旧 head、旧 view 或只含新 Dataset 的 union 不能通过。完整恢复包括 1024 weights、bias、固定 normalization 共 3073 个存储参数；报告实际数值调用、发放 grant 和 encoder forwards 都为零，因为本入口只重建原件。

这是 Artifact 冷存储接缝，不能冒称下一任务数值行为或采用。后续普通 CONTINUE 命令需要创建新 session/rev3、实际新 Dataset 与 ModelUse/Update，完成 gen3 后关闭并重开原 owner，用这个入口比较实际训练返回的整个 readout bytes；该全链运行仍待真实 gate。
