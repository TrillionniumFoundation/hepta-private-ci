# 精确参数采用与后继 worker：v11 完整资格

固定产品输入为 main a2c8f0d4、角色矩阵 2b83b3c2 和59个产品候选，共93个安装路径。原 `just test --locked` 覆盖 infer-worker-host、agentd、intelligence、neuron、learning-artifacts 五包，保留四线程和原 Nextest 重试设置。

## 实际终态

| 阶段 | 结果 |
|---|---|
| 同源 CLI | 成功，31.359秒，SHA-256 3465e967c2a6f55fd57bca73d20ace2b26265ff948862eec4b3c6612a50ba626 |
| 五包测试 | 2,091个执行案例最终通过，37个未执行，794.885秒 |
| 首次失败 | 4个原 deadline 场景在第二次原配置尝试通过；首次失败原件保留，根因未单独识别 |
| scoped just fix | 成功，384.177秒 |
| 最终 just fmt | 成功，18.217秒 |
| 最终源变化 | 三处测试／支持代码冗余 clone 删除，差异1,499字节；按 AGENTS 要求未在最终 fix／fmt 后重跑测试 |
| GitHub 发布 | 58个实际变更拆为19个依赖有序阶段，每阶段168–667行；另一候选路径与原分支相同 |
| 回读 | b30cb88bbd565e4e2dde58d08331a04b0d078ff1 的59个 Git blob 与最终清单一致；58个变更另作逐字比较 |

测试源清单 SHA-256：bdbdbd2370e6886136e9bd92f6055f1f4c990d1d4ed200b3fa85f3e147b8eb0e。

最终源清单 SHA-256：22509e3726c72be794ce7041b44dbdd87a9fd4496190cfc4ac244e47b7bab745。

JUnit SHA-256：ff909968a743b8d29053ea96f2f43a43b33fe98ec978fcb346accf60201f5255。

原 INPUT／ENVIRONMENT 继承 `candidate_paths:51`、旧3e92和旧manifest字段。原件不改，实际身份以新 TESTED_SOURCE_MANIFEST、INSTALLATION 和93个冻结源为准。JUnit 无skip节点不表示零未执行；37来自原Nextest日志。历史v7为1,633执行／1,632通过／1超时及8未执行；v8聚焦为4通过及785未执行；R4为1,766通过及36未执行。不同运行不可相加为独立案例。

## 功能范围

原签名 Decision／Outcome、NDU resolver、V3 generator、独立评价和anchor产生UpdateCandidates；adapter从完整基线head重算norm，物化精确已评价bias字节。实际ArtifactOwner发布generation 2，独立selector选择，下一次实际worker经原FinalUse和两份WAL消费，原始Q24 score从0变为2。冷重开恢复原receipt，不再次计算。错代、旧CURRENT、selector撤销、缺body、损坏文件和时间检查保留拒绝路径。

输入为128行固定合成资格数据。普通任务producer、因果信用、下一代完整Cell commit、未见任务收益和通用RSI仍分别开放。canonical output-history默认保持关闭；恢复资格只有Phase A范围。

## 文件索引

- TEST_RESULT.json、BUILD_RECEIPT.json：原测试和同源CLI终态。
- TESTED_SOURCE_MANIFEST.json：93个实际测试源路径。
- FINAL_PRODUCT_MANIFEST.json、FINAL_VS_TESTED.patch、FINALIZATION_RESULT.json：59个最终源和三处lint变化。
- PUBLICATION.json、PUBLISHED_READBACK.json：19个提交及逐文件回读。

完整日志、首次失败、重试、冻结源码和独立复核另存完整私有归档；本目录作为索引，不替代原件。
