# 同一 Feedback 任务的官方 artifact 收集恢复

本目录保存已经实际完成的收集诊断、官方恢复调用记录和小型原件归档。原科学任务为 `hepta-cell-feedback-ef27-20261209-v1`，provider request 为 `hc-ef93589a693b701a4c4f3974e233f900ea3725b6`，固定 kernel/version 为 `150745572/1`。恢复没有重新 execute 科学任务，没有修改 live release、认证配置或 guards；新增科学运行数为 **0**。

`recovery-originals-no-payloads.tar.gz`：209578 字节，SHA256
`a9e0bbce175d37f127c488489a42a07e66e08ab19118eb1103f9d46c8047e93b`。
归档保留 10 个完整原始文件与 1 个说明摘要，含原 manifest、两次 partial manifest、895 项字节重建 provenance、官方 artifacts 调用 intent/stdout/stderr/result、正式 provider receipt 与 Router `COLLECTED` receipt。它没有重复打包 895 个 payload 或 639050 字节的科学 tar；科学原件在相邻 `../feedback-meta/kaggle-evidence.tar.gz`。

可在一个新目录解包查看全部恢复原件：

```sh
mkdir /tmp/hepta-feedback-collection-review
tar -xzf recovery-originals-no-payloads.tar.gz -C /tmp/hepta-feedback-collection-review
```

当时原 manifest 声明 895 个 payload，其中 780 个路径包含 fixture `.git/`。发布版 `--artifact` 只检查必需产物存在，依然收取完整 manifest；Router 内部 artifact 子进程固定 180 秒预算。两次 partial 下载保留了可验证原字节。使用已发布 `--cache-root` 与原 `--cache-manifest-sha256` 后，provider 重新核验账户、source、固定版本状态和 fresh HTTP manifest，随后正式发布 896 项（895 payload 加 manifest）、3452357 字节，verification policy 为 `fresh-manifest-and-recovered-cache-v1`。Router 保存的原 receipt 确认 `COLLECTED`。

`DIAGNOSIS.zh-CN.md` 与 `MANIFEST.json` 的较早状态字段记录当时已交回主执行者、尚未自行声明 Router 完成；后续 `REVIEW.zh-CN.md` 和归档中的原 Router receipt 补足最终状态。这些历史文件保留原字节，不重写成事前已知结论。

两次外层 runner 的原始 timeout 日志不在小归档中，尚未定位；该缺口在原说明中明确记录。可验证的 partial manifest 与后续官方 receipt 已保留，不能用它们冒充缺失的初始 stdout。工具恢复与科学结果分析是不同范围；这里的收集成功不证明元改进收益。

本目录仅复制和检查已有文件，没有运行恢复脚本、owner、模型或新实验。`COPY_MANIFEST.json` 给出每个保留文件的来源、长度和 SHA256；原件没有修改。
