# V3：代码限额内的预检与正常数据输入

## 限额与正式接口

V2 的正常 Colab plan 已权威失败，exit 2，完整 stdout 为 73 B，错误 COLAB_SOURCE_LIMIT_EXCEEDED。没有执行或分配该预检。该 request ID 和 plan idempotency key 已使用；V3 不给旧 key 更换内容重发。旧权重 fetch 的 UNKNOWN 保持独立。

从已观测的正常 hepta-compute 入口，读取当前固定 release 的受 manifest 校验源码：所有 Colab source 上限为 262,144 B。通用 MAX_SOURCE=2 MiB 不是 Colab 的可用限额。没有修改运行时源码或限额。

正式 CLI 支持 private-input-manifest 与 colab-private-inputs-cpu600-v1。它须配 private-ml-cpu600-as16g-art96m-v1、CPU、固定 timeout=600；不能混用 public-ml profile。CPU600 输入最多 16 个文件、每个 4 MiB、合计 8 MiB、正常输入 ZIP 最多 9 MiB。已认证 Contents 传送声明原件，协议在 child 前后验证完整字节。

完整读取的 colab_private_cpu600.py 为 16,064 B，SHA256 1c300b275fdf0d75d5e25fb012caa829a3979dddd90ba6cee50cc8f4fc5f94c9；resource_profiles.py 为 14,926 B，SHA256 c1ce19614cdf869abb19f77b4bede6c49fb6dffc5a859eb44a6a960065fe97fa。两者均与同 release 的 runtime-files manifest 相符。实际准入仍须正常 plan/execute 回执，读取源码不等于资源已批准。

## 数据与代码边界

仅外置三个原始公开 JSON：config.json 698 B、tokenizer.json 2,114,042 B、tokenizer_config.json 4,834 B，总计 2,119,574 B。来自原固定 revision 与 PUBLIC_ASSETS，保持完整字节和 SHA，不下载、不抽样、不重建 tokenizer。

这些内容明确为 public metadata / private authenticated transport。manifest 的 is_private=true 表示使用这个传输声明，不表示来源私有。官方仓库当前 model card 标注 Apache 2.0，manifest 的 license_name 使用 Apache-2.0。固定 revision README 的页面读取失败已保留，不将当前 model card 冒称为旧 README 的字节证明；metadata 身份仍以原固定 revision 的实际文件为准。

原六个 Python 源、新 runner/guard、cleanup helper、外部数据绑定 helper、构建程序全部留在受 262,144 B 限制的代码包内。SOURCE_MANIFEST、历史 INPUTS 及其他小 JSON 也保留在代码包内。三个外置输入均是 JSON 资产，没有 Python、源码 ZIP、pickle 或其他可执行输入；没有把代码移到数据预算。

freeze 仍包含所有最终文件身份，另列 external_inputs 三个 JSON。代码 archive 必须精确等于全部 freeze 文件减去三个输入，再加 SOURCE_FREEZE；缺少其他文件或额外成员拒绝。原解压/成员数量上界保留，并再次检查代码与数据全部复制后的累计字节上界。

## 绑定、预算和失败处理

外部 helper 只读正常 HEPTA_PRIVATE_INPUT_ROOT，要求 CPU600 attestation 的 schema、task ID、manifest SHA、三文件 inventory、总字节、input_root 和前置完成状态吻合。外部描述还须与全 freeze 一致。开始前核三文件和 attestation，child 结束后再次核原件；正常 runtime 在整个外层 child 结束后再写入其 after-child 证明。错 env/task/identity、namespace 改变、symlink、文件变更或读失败均拒绝。

数据核回原 SHA 后复制到原 prepare 所需 metadata 位置，不执行数据内容。原 prepare、runner、guard 不改，仍最多一次 prepare，直接调用计数门为 1/40/8。静态调用计数 peer 已接受原 runner/prepare 源；这不替代新外部输入边界的检查。

CPU600 的 600 s 只是外层资源声明，不是预期运行时长。内部仍保持 CPU 90/91 s、wall 120 s、cleanup 5 s、8 GiB AS，上层更严限制取最小。CPU600 的 4 MiB 单文件限制被继承；预期单文件均在其内。源与 data 复制/前后校验计入外层，import/tokenizer/检查/写出仍计完整 child wait4 成本。

hepta-input-attestation.json 与 hepta-process-resources.json 由 router 自动加入，不作为用户 artifact 重复申请。完整 runtime attestation 含环境/账户绑定信息，留私有归档；公开材料仅保留必要投影、成本和哈希。

## 新身份与准备状态

新待审 request ID：pft971240-pythia-colab-metadata-preflight-20261231-v3。Rog source、manifest 和三个 data 文件使用新路径；准备中的路径是明确的待部署目标，不宣称已存在。准备阶段生成 data 目录、正式 manifest、受限 source、SHA/容量报告及计划请求草案。

本包不调用 plan/execute/allocate，不导入 tokenizer/模型。root 审源码差异、正式协议、所有输入及限额后再走正常入口。V2 失败原件、已使用身份和成本不覆盖；旧模型 fetch 不重提。

参考：官方模型页 https://huggingface.co/EleutherAI/pythia-14m （ref turn832793436search0）；原 CLI 帮助、固定 release 完整源码与选择性读取回执保存在 contract_sources。
