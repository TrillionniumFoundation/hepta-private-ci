# Natural36 原科学作业与 Git 原件回收

原科学 job 1a286f5a904-774e-3f92 已权威 exit0。其原 artifact-manifest.json 声明完整11文件（10 payload 加 manifest），总5469231 B。complete=true 是原科学输出状态。

## 当前状态：11 件已完整核验

2026-12-18 的独立只读复核确认：固定研究快照 `1623d7d57460810f42101669b00e70ed435f0f16` 已有全部 11 件，合计 5,469,231 B。`git archive` 取得的每件原字节与 Git blob、原 manifest 的大小/SHA256 一致；四个 NPZ 均通过 ZIP CRC 与 `allow_pickle=False` 全数组读取。`outputs.npz` 是完整 2,945,275 B，不是前缀。指标和配对复核见 [posthoc review](../../../posthoc_review_20261218/README_ZH.md) 与其中的便携脚本/JSON；没有重跑模型、RNG或训练。

## 保留的历史状态与失败

本说明最初发布时，只回收到5件原字节：artifact-manifest.json、result.json、image_metadata.json、muni_weight_bindings.json、progress.json；另外6件仍在按原版本回收。该判断描述当时状态，已不代表上述固定快照。两次正常 Git 上传超时及一次同 commit 传输 reconciliation 超时仍分别保留在 ../../archive/，本次没有删除、替换或重放历史失败记录。

原件目录只用于原11文件。当前目录独立保存 H 原 launch/status/logs，避免把说明文字混入要求exact namespace的科学输入目录。H原JSON文本未经过JavaScript Number重写，保留大整数fingerprint。

逐文件 bytes/SHA256/Git blob 现记录于独立 posthoc `REVIEW.json`；本说明和复核材料位于原件目录之外，原11件保持不变。
