# 177 世界允许输入与原始导出：完整私有归档

科学导出、接口与全部输入输出身份已发布为 commit `701bbc3596a9d1679d8ae8f79bc8e8a3b9c08a7f`。本补充只进行已保存字节的去重打包和核验，没有再次运行导出、Actor、head、DP、LP 或参数修改。

完整包：`Hepta_Reward147_Development177_Own_Inputs_Completed_Export_20261221_0b80.private.zip`。

- ROG 路径：`/home/qian-qi/wsp0b80-head147-reward-only-export-preparation-v1/delivery_complete_v1/Hepta_Reward147_Development177_Own_Inputs_Completed_Export_20261221_0b80.private.zip`
- 长度：42,834,895 字节。
- SHA256：`d5dc82dc3160d63b50409d0631cbebb16f0daa01b13b4f523e4589621045d9be`。
- 独立文件版本：`66306:32644165:42834895:1797922361439575157:1797922361439575157`。
- 1,983 个逻辑文件，原逻辑字节 62,963,951；去重为 1,628 个内容对象，共 43,643,788 字节。另有一个 `BUNDLE_MANIFEST.json` 成员。
- Bundle manifest：343,272 字节，SHA256 `7cd3e88abe4a29b32e60ec87945fde55bb22cd16cf0b9fc75a72e9a26e1f5fd5`。

内容包括已冻结源码、协议、完整选择清单、1,254 个隔离的 own-development177 输入对象、全部 717 个原始导出文件和保存字节核验记录。不包含原 152 MB 混合归档中未获准的 independent / truth / R3 / 两批64载荷。

恢复按 `BUNDLE_MANIFEST.json.files` 映射进行：每个 `path` 的原字节来自 `objects/<sha256>`，并再次核验 `bytes` 与 SHA。该包保存已完成事件，恢复文件不构成重新执行原 once 身份的许可。执行器级回执与源码发布回执另在 Git 同目录保存。

唯一打包 H job `1a29c860a7b-d253-870a` 为 durable succeeded / exit0，完整 stdout 722 字节、stderr 0。全部 ZIP CRC、所有内容对象 SHA 和成员全集已核验，另由 H `file_info` 独立重读整个 ZIP 的 SHA。CPU（收据前）0.876281802 秒、wall 0.921870032 秒；属于保存字节工作，不计为新科学实验。

Library 当前配额已满；本包尚未上传到 Library，也未在 Git 存入 42.8 MB 原 ZIP。完整包与已解开的原文件均留在上述私有 ROG 目录，所有复现源码、输入身份、输出身份、主要结果、参数原字 hex 及执行证据已存 Git。没有删除用户其他资料来腾空间。
