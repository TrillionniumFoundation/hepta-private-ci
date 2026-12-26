# MEM 完整结果冷回读：原始证据包

最终九源已由主代理发布到 `c2ca640cd7ddf63952439b3b9cbf8c80852a3ec7`，tree `dd7fbdaa94f243a660c83652ca34c94df48dea26`。这是四个小提交的终点，同时包含 Sequence 的已发布改动。实际 MEM 资格基于隔离基线 `8e2af71d0399ab66a8505cb26529a4353899bae7` 加冻结 SOURCE_V1；五个旧路径的基线 Git blob 已逐项核对。

## 实际完成

- `just test -p codex-hepta-neuron --locked`：358/358 PASS，0 skipped，原始日志/门槛和终态回执均保留。
- 八个独立宿主进程全部退出 0，f0 调用依次为 5/0/0/0/0/0/5/0，共 10。两个 producer 各 WRITE(0) 五个微步；冷提交、旧结果重复、存在新 pending 的重复、拒绝、缺失材料冷读均不构造原生 port。Sparse 部分使用明确标注的模型 fixture。
- 原始检查器已生成 PASS，完整原生 88-byte 帧、完整 first/latest 状态、完整 receipt、原 CommitV1 payload、阶段 journal 链和字节不变性均在同一实际产物上核对。
- scoped `just fix` 退出 0，九源字节没有改变；保留原有 large-enum 警告，没有引入 Box 或 lint 豁免。随后 `just fmt` 与 `git diff --check` 均退出 0。按仓库规则，fix/fmt 后没有重跑 Rust 或原生资格；最终清单同时保留已测与最终源码身份。

## 必须保留的实际失败

外层 native job `1a2a2a6db0c-d253-128fd` 的终态是 **exit 1**。八个宿主阶段成功且检查器输出 PASS 后，runner 把命令回执也命名为 `INDEPENDENT_CHECK.json`，create-only 写入发生文件名碰撞。该 job 不改称成功。

原 V2 runner、原 PASS、原 stderr/stdout 和原失败回执均保留。V3 仅修正命令回执名字，没有执行完整 V3 runner。只对既有产物调用未改动的检查器，新 job `1a2a2a91e27-d253-12950` 明确退出 0；101 个原文件逐 SHA-256 前后不变，新输出与原 PASS 字节相同。此项增加的 native/Rust 调用均为 0。

## 包内入口

`SOURCE_MANIFEST_V1.json` 与 `SOURCE_V1/` 是实际测试源；`FINAL_SOURCE_V1/` 是已发布最终源及两份差异。`TEST_V1.*`、`FIX_V1.*`、`FMT_V1.*` 为真实命令日志。`NATIVE_V1/` 保留实际二进制、固定原生库/桥、八阶段快照、原始 f0 JSONL、原始材料、checker 输出和只读重核记录。`MCP_RECEIPTS/` 保留原工具启动/终态证据、失败和静态审查历史。`RAW_MANIFEST_V1.json` 给出包内原始文件的完整长度、模式和 SHA-256。

## 已解决与保留边界

已保存且成功同步的完整原结果可在冷进程中通过原 commit 路径消费，不恢复 Admitted token、不重新 acquire/dispatch；已完成结果可在同 partition 有新 pending 时返回原 receipt，当前 state/pending/witness/journal 保持不变。

原生完成到材料成功同步之前的缺失窗口仍存在。资格只模拟该窗口留下空侧文件并正常退出；冷读保留 pending、拒绝重新 prepare/reset，未实现自动 abort/redispatch。16 KiB 是逻辑单槽上限，不是物理磁盘预留。这里没有掉电实测、敌对宿主来源认证或 native exactly-once 承诺，也没有科学 E、新任务收益、RSI 或 Agentd 默认产品接入的完成声明。
