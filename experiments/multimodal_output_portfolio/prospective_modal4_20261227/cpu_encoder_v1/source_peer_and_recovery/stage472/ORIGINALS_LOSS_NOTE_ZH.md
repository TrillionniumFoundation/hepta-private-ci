# 未发布原件丢失与本交付范围

本文件是执行工作区被替换后的新说明，不是旧 Stage472 V2 或 costly-information 原运行报告的逐字恢复。

## 已保留的原始事实

Stage472 V2 唯一完整 preflight 实际 exit 1：读取 ndu_costly_information_control_v1/actual_v1/ARCHIVE_REPORT.json 时发生 FileNotFoundError。SURVIVING_CACHE.json 保留原请求、完整工具返回及原始堆栈；本轮没有再次执行 preflight。

当时限定元数据清单报告 181 个声明路径、136 个不同解析路径，全部指向已不存在的 /tmp 文件；其中 91 个不同文件已有发布来源，45 个未发布文件属于 costly-information 两个原运行。该 196068 B 完整清单自身随后也随执行文件系统替换消失。本交付只保存其已存在的摘要与历史 SHA，不从摘要重建它，不声称已经重新核对全部 136 文件。

作者的原失效报告 ORIGINAL_LOSS_REPORT.original.json 已从 desktop 完整读取并核对 3753 B / b853df4be95a1926e502bbce69aa060d79b8e660ca7a869f1bf04aa6a71b7d1f。它记录两份原 ZIP 未恢复、限定库存的 ENOSPC 与 exec-server 失败，并明确不声称穷尽所有未知缓存。报告内 surviving_at_last_successful_read 是当时的观察，不是新执行文件系统的存在性声明。

## 不改变的历史边界

旧 V1 FAILED 与旧 V2 后续运行的历史状态不重写；遗失执行正文或 ZIP 不能用源码、数学公式、摘要、已有 SHA 或后来重验输出替代。根已授权的后续 V3 如运行，应按新源码、新原件和新尝试记账，不称旧原件恢复。本交付没有进行该重验。

已提交 Git checkout 的恢复只证明可重新取得已发布字节，不自动恢复原未发布 Stage472 映射、脚本、完整缺失清单或 costly-information 执行原件。因此这份 delivery 仅供增量保全现存同行审查、真实失败缓存和失效说明，不表示 Stage472 预检已经通过。

## 新 CPU 同行证据

peer/ 保留当前实际存在的九份 CPU-28 同行文件，逐字复制且逐项 SHA 核对。同行报告和完整八成员 packet 另已写入 desktop 并完整读回；这套新同行证据不依赖丢失的旧执行工作区。只审源码、身份和接口，没有模型、目标、窗口、环境安装、normal START 或 Git 操作。
