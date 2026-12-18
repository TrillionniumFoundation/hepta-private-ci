# 新 8 内容：有界获取请求，尚未执行

MANIFEST.json 固定 brick、cell、coins、eagle、gravel、ihc、retina、skin 八个文件；根代理已核对官方 registry 的原始 URL/SHA 和来源许可说明。列表未根据新模型表现挑选，仍是异质跨内容压力组。coins/ihc 保留官方“No known copyright restrictions”措辞，其余明确 CC0 或 public domain；没有新增许可接受操作。

本包完整提供 189 行 ACQUIRE.py、精确 REQUEST.original.json、manifest 和原始语法/绑定核验结果。Python ast.parse 实际通过；request 中的源码/manifest 字节、三个 Git blob 均由本地标准库计算并与发布对象匹配。这个核验没有执行 ACQUIRE.py 或发送网络请求。FREEZE.json 列出完整 SHA256。

唯一待审请求的 idempotency key 是 ndu81f0-public8-cba1d351-20261218-v1。使用原 desktop venv，创建新目录 /home/qian-qi/HeptaRuntimeTasks/ndu-public8-cba1d351-20261218-v1。源和 manifest 的 Git blob 在远端执行前检查；在写新命名空间前还检查原 venv/包版本、旧源码/metadata SHA、实际 cgroup MemoryMax 1 GiB、CPU 100000/100000、nice 15 以及隔离/禁止字节码标志。

仅允许八个固定 GitLab HTTPS 请求；不跟随重定向，无自动重试，无候补图像，无凭据或账户操作。单图硬上限 8 MiB、原始图像总上限 32 MiB；这些是前瞻上限，真实总字节还未知。network alarm 为 120 秒；余下内部验证受启动后 140 秒期限约束，H 外层 150 秒留发布余量。原八图传输 receipt 证明同 host 曾直接获取固定 GitLab 地址、零重定向，本包不据此保证当前网络必然成功。

成功响应先核对冻结 raw SHA，然后再用原 Pillow 与官方 CLIP 变换解码/预处理。必须单帧 PNG/JPEG、预定尺寸、最多 8 百万像素；每张新图都与原 8 图及本组其他图做 RGB SHA 和官方 224×224 preprocessing SHA 排重。上述字节排重补充来源/内容审核，不能独自证明统计独立或预训练数据无交集。

保留每个下载过的原始文件、当前字节数和 receipt。遇到失败停止，不改变名单、源或容差；创建命名空间前的失败由 H 原生标准错误保留，创建之后的失败也写 ACQUISITION.json。原资产目录始终只读。允许导入已有 torch/torchvision 完成确定性图像变换，绝不加载模型权重或调用 CLIP/MUNI forward。

这次完成只会关闭新媒体字节与预处理准入；之后仍需冻结新 context/noise、三种同 16-NFE 方法的实际科学请求和完整费用。新 CLIP/encoder 的 forward 不包含在此请求内，也不能从后续账本略去。这里没有请求执行任何新的生成实验。
