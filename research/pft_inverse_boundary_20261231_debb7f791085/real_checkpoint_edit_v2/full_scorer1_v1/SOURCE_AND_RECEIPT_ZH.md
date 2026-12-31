# 完整第一层读取结果与执行环境恢复状态

## 已实际完成的工作

原绑定 `model.safetensors` 的完整 `scorer.1.weight` / `scorer.1.bias` 已由独立受限任务读取，正常退出 0。完整模型文件 643,835,514 字节的 SHA256 为 `9d628fd971b700382ac6f65920a86f149777b2e748e0c955fb3b19695aa8f204`，本次重新流式核验通过。读取只在同一个只读文件描述符内进行，前后 dev/inode/size/mtime/ctime 相同。

base canonical identity 为 `24a87544b623b73d2a94e8e7110c7e640e1b1d88f15f234540ef252a4ed29af7`，manifest SHA256 为 `3e5ec6c86be1cfa0bad3835467a7dd4b06f59f76dc956e920a3fcd2de6428701`。header 实际长 17,504 字节、共 170 个 tensor，SHA256 `22ab94329063133fdd2944997b906bb6076d2cfd3e43eb05d7ea92187e9c3984` 与先前审计相同。所有 tensor 的 dtype、shape、字节数、偏移及完整无重叠覆盖均校验。

原 Laya 0.3.28 `common.py` 的 Git blob `45b5e2a43d437cb50e4ac41320c4c18181749cda`、SHA256 `09367ede4c900fba2116e3dfdfe857dce63aa717e773b63f91051a1bc1191e7f` 已与本地原源码匹配；原 `model.py` / `resident_model.py` 决定四行 LoRA 的模块关系与物理范数语义。读取复用 `verify_base_and_head.py` 的完整哈希与偏移读取方法，没有编造 tensor 名称或调用模型加载器。

本次完整重哈希对象是模型文件和绑定 manifest。其他 tokenizer/config 文件未在这个轻量任务中重新哈希，其先前全 snapshot 证据保持原作用域。

| 源 tensor | dtype / shape | 文件绝对字节区间，右开 | 新 NPZ key |
| --- | --- | --- | --- |
| `scorer.1.weight` | F16 / 768×768 | `[642649720,643829368)` | `base_scorer1_weight`，F32 |
| `scorer.1.bias` | F16 / 768 | `[642648184,642649720)` | `base_scorer1_bias`，F32 |

程序将有限 F16 精确扩宽为 F32，另存 `binding_json`。读取 bias 是为定义仿射映射，不授权编辑 bias。

产物 `full_scorer1_base.private.npz` 为 **2,365,954 B**，完整 SHA256 **`cb6c0fcc0a53ea246239d03cbdb257313f186b7685e5402e9d07098f7e54198a`**。源 weight payload SHA256 为 `5b84908fe8f1981b0fb69cc6154dafc8a82005b214416724ffc31552d2d12f18`，F32 weight payload SHA256 为 `0929ef55457361195de8e3575f05164d8107321fcee97bc0b9d4b8319010b545`。

## 先前完成的下载与本地核验

该 NPZ 已实际分 37 块成功下载；每块最多 65,536 B，全部请求绑定同一个工具返回的 `expected_version`。本地验证每块 SHA、偏移连续性、总长度、EOF 及最终完整 SHA。原 `TRANSFER_RECEIPT.private.json` 从保留的工具结果精确恢复，记录的是这次已发生的完整传输。

随后标准库字节核验真实通过：新完整 weight 的前四行与 v3 实际捕获逐字节相同；bias 前四项与 v3 相同，完整 bias 与先前 verified safetensors 切片相同；全部 F32 payload 缩回 F16 的 SHA 与源 tensor 相同；原 v3 两份 feature、head 和 terminal 的四个 SHA 再次相同。

`verify_download.py` 从已见源码恢复后 SHA 仍为 `c1017bd3d51fbd52f6acd474f16fd1489ea47917ac2e225d3971e1ce3bad7a90`。`LOCAL_BYTE_VERIFICATION.json` 按已观察的成功工具输出恢复，保存原验证事实，不是重建环境中的新执行。

## 资源与成本

任务内实测约束为一线程、一核 affinity、nice 15、`RLIMIT_CPU=[60,60]` 秒、`RLIMIT_AS=[2147483648,2147483648]`；内部 alarm 和 H supervisor 都是 120 秒。H 入口另声明 CPUQuota 100%、MemoryMax 2 GiB。写入只发生于新的任务产物目录。

提取进程观察到 wall **1.0792110949987546 秒**、CPU **0.430957123 秒**、峰值 RSS **30,973,952 B**。完整模型哈希读取 643,835,514 B，所选 tensor payload 另读 1,181,184 B。NumPy/Torch import、模型加载、head forward、encoder forward 均为零。这些成本不含控制器往返、下载和本地核验。

原本地核验 CPU **0.115399222 秒**，wall 约 **0.115396 秒**。原三份实际 NPZ 共 4,925,175 B，加新文件共 **7,291,129 B**，尚未计未来 runner 与其他必需输入。旧声明 shape 上界 7,347,284 B 再加本文件会超过 8 MiB，不能直接把新文件塞进旧最坏预算而宣称已准入。

## 环境重建后的当前状态

执行环境随后重建，临时目录丢失。原提取源码和 plan 从保留的上传 base64 精确恢复，header 从保留且校验过的首块恢复，job/status/receipt 与 37 块传输元数据从保留工具结果恢复。数学和本文是明确标注的新排版重建；原初稿 manifest SHA `439d9c3c58c6495b7f9ae92b5e4245f2d46373f1b084e08ea47cd4540d48ef3c` 仅为历史标识。

恢复初期 H 曾返回 `tunnel_client_not_connected`；连接恢复后已直接取回同一不可变版本输出，37 块的偏移、块 SHA、EOF、总字节及完整 SHA 再次通过。完整 NPZ 现保存在持久目录，并回链本研究目录；新增传输事实见 `TRANSFER_RECOVERY_RECEIPT.private.json`。没有重新读取 643 MB 模型、运行提取或重跑 98 次 encoder，原本地 tensor 语义核验仍保留为历史执行。当前具体恢复状态见 `RECOVERY_STATUS.private.json`。

完整端口仍需新 profile、实际 F32 基点一致性、rank-two 可实现性、非线性与原保护/action/质量门检查。源码当前拒绝扩展 rows 或超过 4096 个有效物理坐标；这里没有修改或绕过这些门。
