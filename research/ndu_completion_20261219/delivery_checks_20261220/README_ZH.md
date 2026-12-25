# 发布内容与仓库大小检查

本目录保存实际检查及其固定来源。它不替代 GitHub required checks，也不表示研究分支已经合并到 main。

## 发布内容身份

`published_files.json.gz` 记录从本轮起点 `c11481263abbf48c01b4b5ae5c928df5b2810f0b` 到 HIA 结果提交 `5547d1a07412ac9929e764a8e83f307482e8824a` 的全部 113 个变更文件。逐一计算本地 Git blob ID，并与实际 fetch 到的远端 Git tree 对照，**113/113 相同**。每个条目同时保留 bytes 与 SHA256。该清单的范围截止到上述 HIA 提交，后继检查文档与 allowlist 提交不在这 113 项内。

`github_observation.json` 保存同一阶段的 PR、main 与检查状态：研究 PR 仍 open，main 仍为 `dd25ea192c1be82044066706d38d894f74865ee6`，检查为 queued/pending。该观测只属于记录的提交，不能继承为后继提交的通过状态。

## 既有大小规则下的完整 PR 检查

使用仓库原 `scripts/check_blob_size.py`，保持 **512,000 bytes** 上限及确切路径 allowlist 机制。检查范围为 API 当时给出的 PR base `a7c6c37848ffaddba8f4addd808c4a97945b3975` 至研究提交。

首次检查采用拟新增的三份本轮原件路径，仍发现此前用于训练的原 joint generator/data archive 超过限制。完整失败 stdout、stderr 与 exit 1 收据均保留。该原件是复现实际模型、数据划分和外部评价的必要输入，摘要已在冻结协议和后续运行中使用；本轮没有改写它的字节。

随后在 `67b1b82589032777a82c9c004545bf71479d2253` 按已有机制登记四个确切路径及 SHA256/bytes：原 joint 生成器与数据原件、本轮两份紧凑训练原件、完整仓库观察清单。没有加入目录通配符，没有提高上限，没有更改检查脚本。源码及数据内容不变。

最终检查先确认本地脚本和 allowlist 与该已发布提交逐字相同，再运行原脚本：**2,172 个变更文件，exit 0，零大小违规**。完整输出与执行收据为 `blob_policy_final.*`，实际检查部分约 23.660 秒。首次运行含 Git 部分克隆对象补取，两个墙钟范围不作性能对比。

可复查的等价命令为：

```bash
python scripts/check_blob_size.py \
  --base a7c6c37848ffaddba8f4addd808c4a97945b3975 \
  --head 67b1b82589032777a82c9c004545bf71479d2253 \
  --max-bytes 512000 \
  --allowlist .github/blob-size-allowlist.txt
```

执行该命令应使用上述提交中的脚本和 allowlist。这里是对一个确切 PR 范围的实际本地规则验证；主线所需 `CI required`、`Architecture required` 仍由对应目标提交的真实结果决定。

## 原生源码身份

`native_tree_equivalence.json` 对照隔离 pocket4 checkout 的 `733dfa5efcb6dca953836d0cb09586d608415b97` 与 HIA 结果提交 `5547d1a07412ac9929e764a8e83f307482e8824a`。两者的整个 `codex-rs` tree、根 `justfile` 及根 `.cargo` tree 相同。该身份对照可以说明后续必要原生测试使用同一 Rust/构建配置；它本身不构成测试通过。
