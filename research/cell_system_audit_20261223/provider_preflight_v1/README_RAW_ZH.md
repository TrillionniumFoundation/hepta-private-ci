# Provider preflight 原始资格与交付

最终三源已由主代理独审并发布到修复分支：

- commit：`34d1d920b9f34a1f9f912f4bc323b19be99e0ef1`
- tree：`fefffb7167631c69b4635b343009bf7c159ef8a7`
- parent / 实际组合测试基线：`c2ca640cd7ddf63952439b3b9cbf8c80852a3ec7`

实际结果为 5 / 5 精确定向测试通过，完整 Agentd 343 / 343 通过、6 个既有跳过。Scoped fix 命令为 0；范围门检测两个非目标 Clippy 变换而退出 1，这个原失败保留。逐字证明和留档后只恢复两个 baseline 文件，随后 fmt、diff-check 和最终范围检查退出 0。没有格式后复测。原首轮构建取消记录也原样保留，发起者不可识别。

## 交付文件

| 文件 | 字节数 | SHA-256 |
|---|---:|---|
| `FINAL_SOURCES_V1.tar.gz` | 17,716 | `7d2149045f7ce2f2f98f66c4dfda3edc7457a139c8fcee305097e53ff233c3e9` |
| `RAW_EVIDENCE_V1.tar.gz` | 191,780 | `cdb2f722caa06453412e2d75e6bef43117a1ebbaec502538954b5fd787e40d5b` |

原 raw archive 来自 Pocket 的 `/home/alex/work/cell-fcf2-provider-preflight-raw-20261223-v1.tar.gz`，打包 job `1a2a2ddb5a5-d253-12ef2` 成功。三个传输块均绑定同一版本并分别核验 SHA；完整归档及其 76 个成员全部核验，其中 75 个文件绑定在 `RAW_MANIFEST_V1.json` 中。该 manifest SHA 为 `74242b66b844552fe861e076e56ca5f0f9725f5095d0b3fffd9dc1c8c31c2b75`。`COLLECTION_CHECK.json` 是本地收集核验记录，`RAW_TRANSFER_CHUNKS.json` 保留分块身份，完整解包在 `RAW_EVIDENCE_V1/`。

Raw 包包含原始/最终源码、前后快照、两项非目标自动修复的完整 before/after、测试和格式原日志、执行器各版本与精确差异、原取消元数据、MCP 执行回执和静态审查材料。没有复制整个 Cargo target，也没有复制 1.45 GB 的历史 CLI；完整身份、来源与前后观察回执均已保留。构建依赖来源由已发布组合 Git commit 和锁文件身份固定，而不是声称这是全仓离线镜像。

`EXECUTION_ATTEMPTS_ZH.md` 逐阶段解释所有成功、取消和范围拒绝。`FINAL_SOURCE_REVIEW.md` 解释最终生产字节与已测版本相同、测试文件仅排版的依据。原始 source manifest 的 `rust_executions: 0` 描述冻结时点，不是最终执行状态。

## 适用边界

这片关闭的是启动时 canonical runner/provider 配对检查的顺序缺口。正向场景通过此门后有意停在既有 AuthBus 配置拒绝处，没有证明完整 daemon 启动、默认生产 provider 安装、GitHub 全仓 CI 通过或 RSI 成功。MEM 新消费链将使用以上发布 head 单独实现和资格，不能把本片或旧 MEM 原生调用迁移记为新链通过。
