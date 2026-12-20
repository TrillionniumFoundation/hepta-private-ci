# 实际 tokenizer 资格与执行器更换后的证据边界

本目录首次实际调用了 resource-control 分支 corrected v3 的冻结 tokenizer admission，使用原失败 Colab 归档中回收的真实 Qwen tokenizer，并安装真实 `tokenizers==0.21.4` 与 `transformers==4.51.3`。首次运行进程退出 0，工具观察到通过；原 Colab no-normalizer/NFC 失败仍是失败。

随后在安装独立 CPU PyTorch 环境时，执行器连接报告 `executor key changed during session recovery`。检查发现临时仓库、tokenizer 原件提取目录以及独立 Python 环境已丢失。原 Library 归档仍存在。实际 processor preflight 和 autograd qualification 在该事件前均未启动。

`RECOVERED_OBSERVATION.json` 是从已经返回的工具观察恢复的表示，不是丢失的 `tokenizer_v1/VALIDATION.json` 或 `TOKENIZER_ADMISSION.json` 原件。不补造这些原件，不宣称原件哈希闭环。`validate.py` 与 `INPUT_PROVENANCE.json` 曾完整读取，现按读取内容恢复；新的完整执行应保留新的目录和身份。

CPU wheel 已下载完毕并核验安装空间，但安装进程在传输中断后没有可回收的最终退出状态，故记作安装完成性未知。此次变化的原因未证实。不得将它写成 PyTorch 验证失败、已完成资格或原云训练状态。

后续资格保持冻结源、固定输入、依赖版本、容差与 seed 不变，不运行模型权重或 GPU，也不重启原未知云训练。新的本地执行有独立结果身份，不能覆盖这段证据缺口。
