# 已保存 CLI 来源与不可跨越的资源门

本次没有新provider查询。以下来自原真实HELP/EVALUATE返回与请求，完整封套、字节流、可用STATUS/START保存在evidence/cli；来源路径/SHA见SOURCE_EVIDENCE_IDENTITIES，派生stdout另存不替代原件。

```sh
/home/qian-qi/.local/bin/hepta-compute --help
/home/qian-qi/.local/bin/hepta-compute evaluate --help
/home/qian-qi/.local/bin/hepta-compute evaluate --provider colab --account qiqian --accelerator cpu --timeout 60 --json
/home/qian-qi/.local/bin/hepta-compute evaluate --provider kaggle --accelerator cpu --timeout 60 --json
```

这是resource router的evaluate，不是HIA program evaluate。原help支持provider kaggle/colab和accelerator T4/cpu；本包不加新flags，不使用plan/execute/adoption/认证变更。原wrapper470B/SHA `bb872d00d0b7139d972d196c0e0059423713bf722ee77c5247d44f21dcb00d85`只转交已安装bootstrap。

原Colab资格normal `1a2b91d80df-49c7-f94` 给qiqian authenticated/ready=true、active_runtime_count=0，明确quota不是allocation保证。后续旧风险任务normal `1a2b935c210-49c7-11c2` 实际REJECTED/COLAB_RUNTIME_NOT_TASK_OWNED，owned runtime/kernel均false、submit attempts均0、provider not_dispatched。这不是本paired的实际，也没有被改为成功。

原Kaggle资格normal `1a2b91d864e-49c7-f95` 对qiqian/sunfo/tomas三账户均authenticated=false、ready=false、HTTP_ERROR。未来状态不能由这些旧观察猜测；如根执行新discovery，只能用新key保存全原件。新模板未被发出，也不会自动更改权限。

已保存resource_profiles.py14926B/SHA `c1ce19614cdf869abb19f77b4bede6c49fb6dffc5a859eb44a6a960065fe97fa`的LIMITS分别为：legacy600s/art32MiB；research3600s/art128MiB；public600s/art32MiB；private-ml-cpu600-as16g-art96m-v1为600s/art96MiB；private-owned-encoder-cpu1560-as16g-art96m-v1为1560s/art96MiB。

paired outer3700s/normal3800s与每臂2.25GiB ZIP_STORED上限不匹配这些合同。旧实际运行快或压缩率高不构成准入依据。ROG绝对文件路径、原解释器和native锁也未迁往云；云版本须独立合法资源／输入合同和新source，不能修改已部署门或静默替换backend。
