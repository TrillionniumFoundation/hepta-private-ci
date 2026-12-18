# Natural36 原科学作业与 Git 原件回收

原科学 job 1a286f5a904-774e-3f92 已权威 exit0。其原 artifact-manifest.json 声明完整11文件（10 payload 加 manifest），总5469231 B。complete=true 是原科学输出状态。

本次提交先保留已完整回收的5件原字节：artifact-manifest.json、result.json、image_metadata.json、muni_weight_bindings.json、progress.json。其余6件正在按原版本回收，当前不声称 Git 中11件已经齐全。两次正常 Git 上传超时及一次同 commit 传输 reconciliation 超时分别保留在 ../../archive/。

原件目录只用于原11文件。当前目录独立保存 H 原 launch/status/logs，避免把说明文字混入要求exact namespace的科学输入目录。H原JSON文本未经过JavaScript Number重写，保留大整数fingerprint。

后续完整回收会由独立transport delivery绑定每个bytes/SHA256/Git blob，并更新本说明。没有重跑模型、RNG或训练。
