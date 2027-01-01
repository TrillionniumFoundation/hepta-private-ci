# 冻结参考的实际跨 Python 装载

此项在本地工作区完成，属于冻结 v3 参考，不是 Colab 完成回执，也不是规范实现的 native 资格。

| 解释器 | Python 3.12.16 原头 | forward 状态 | fresh 编译 |
|---|---:|---:|---|
| 3.13.5 | 17/17 | 233/233 | 全部字节一致 |
| 3.14.11 | 17/17 | 233/233 | 全部字节一致 |

每次 23 个输入运行前后 SHA-256 不变。计时段分别 0.227418216、0.266842417 秒，不作为跨设备性能比较。

原脚本及完整结果位于 [FROZEN_REFERENCE_V3.tar.gz](FROZEN_REFERENCE_V3.tar.gz) 的 qualification/，文件分别为 verify_frozen_heads_across_python.py、python313_result.json、python314_result.json。使用归档内 frozen_reference/ 作为 source root，输出必须是新文件。

原 Colab 执行及释放仍未知，见 [云端状态](CLOUD_STATUS_ZH.md)。
