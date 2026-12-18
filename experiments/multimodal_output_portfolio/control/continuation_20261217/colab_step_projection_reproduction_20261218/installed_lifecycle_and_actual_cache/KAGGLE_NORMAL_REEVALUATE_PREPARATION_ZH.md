# Kaggle 普通入口：重新评估准备

状态：仅准备，未执行 evaluate、plan、execute 或 model 下载；本文件不宣布 Kaggle、GPU、固定模型版本或四模态推理已经可用。

## 为什么现在值得重新观测

ROOT 最后一次实际资源评估为 2026-12-18 07:47 UTC，Kaggle 三个既有账号均为 HTTP_ERROR；此后已过去数小时，且 ROG 普通管理入口曾恢复成功。早先错误应保留为当时观察，不外推为永久不可用；主机连接恢复也不等于 Kaggle API 已恢复。

一次新的正常资源评估可以消除过时的资源假设。它必须由 ROOT 当前 owner 发起，使用已观察到的普通入口和现有凭据路由；本审不发起 H，不处理或读取凭据，不从其他入口重放未知动作。

## 已读源码支持的准确 argv

```json
["/home/qian-qi/.local/bin/hepta-compute","evaluate","--provider","kaggle","--accelerator","T4","--timeout","600","--json"]
```

依据：installed base 原 Git `7b440647992d6a19747b72552a3be602a9542584`，SHA256 `bd9096289d9e1a8612488f96fb0c91c984e504fef07c0a77d5e7c3050c5ee5e9` 的 parser、Router.evaluate、Router.probe；本次再次逐段阅读。
evaluate 的 `--json` 为真实支持参数，execute / inspect / collect 的参数定义不同，不把它们混用。
`--timeout 600` 是拟执行工作所需的 compute duration，用于 GPU quota 资格判断，**不是 evaluate 管理进程 600 秒的整体 wall deadline**。
具体 H 父进程身份、外层时限和资源参数仍由 ROOT 使用已准入的正常管理规格绑定；本文件没有放宽它们。

未指定 `--account` 时，正常 router 列出 provider 下既有配置账号并按普通顺序评估。
evaluate 调用 probe 并汇总；Kaggle probe 经普通 launcher 调用 `batch quota` 和 `batch readiness --request-id <assessment-key>`，没有在这些已读分支中调用 plan、SaveKernel、execute 或分配 runtime。
router 内部用 assessment UUID 为这次观测命名；这是实现里的正常评估身份，不是重放旧科学 request 的新 key。
普通工具内部仍可能做既定锁、OAuth 缓存或账本维护；本说明不把“没有模型执行”泛称为“完全没有任何本地状态变化”。

## 这次必须保留的实际返回

- 完整原 stdout/stderr、exit/timeout、argv、H 原 job 身份及观测时间；不能只摘 ready=true。
- 每个 candidate 的 provider、account、authenticated、account_identity_sha256、ready、blockers、observed_at/completed_at。
- resource.remaining_seconds/eligible、submission_ready、notebook_scope_ready、submission_route；缺字段按缺失记录。
- 顶层 quota_is_allocation_guarantee=false 和 automatic_account_rotation=false 的真实语义。

若仍 HTTP_ERROR，报告本次准确错误和时间；不为获得成功结果更换凭据、账号路由、profile 或内部特殊入口。
若 H 启动本身 unknown，仅对原管理身份正常对账，不把新 launch 或替代执行当作读取完成。
若任一账号 ready，仍须后续合法 plan 的实际固定身份和未过期 lease；quota/readiness 不保证分配成功。

## 实际 ordinary model-source 来源已经闭合

已交付的完整包为 Git DELIVERY `d55e1ec64449c57fc43c6070e04e89c75500efbf`，包含当前 RESOURCE_ROUTES、SOURCE_SCOPE、实际安装链阅读账本及 Version 1 计划。
普通 shell 实际分流到两套账号 launcher，再进入各自真实 batch release；完整 backing kaggle_jobs.py 为 66,760 B / SHA256 `5d509f9dff6498aadae56527752f70aeede62388f67b5e43605ede88c5fb85ef`。
这里没有借用旧 57,631 B 或 v13 的 70,039 B 副本冒充 ordinary 当前实现。
已核参数链把 model_sources 经正常 create-only submit 传到 SaveKernel 的 model_data_sources；这证明支持的接口路径，未证明某一模型实际可挂载。

候选 `google/embeddinggemma-2/transformers/embeddinggemma-2/1` 来自官方字段与五段 model-source 语法的组合，数字 Version 1 的实际文件列表、完整文件 SHA 和可访问/可挂载性仍待普通只读证据确认。
不得把该 Kaggle 版本视作已等同 Hugging Face revision `f9972ac22e696a105c482202646979e33e4b5a1e`。
provider 正常 input mount 若确实在受限 child 启动前完成，可以提供只读大权重；不能把这一条件性源码路线写成已挂载成功，也不能修改 FSIZE 或拆权重规避原上限。
四模态 smoke 的文字、声音、图片、视频输入、完整模型/processor 依赖和固定输出验收仍采用现有只读计划；没有新创建 fixture、安装依赖、加载权重或推理。

本次待解除的是“资源状态是否仍与数小时前相同”这一窄不确定性。模型文件身份、许可/访问、真实挂载、设备显存、依赖兼容、600 秒工作预算与完整 collect/release 都仍是独立实际门，不能由 evaluate 替代。
