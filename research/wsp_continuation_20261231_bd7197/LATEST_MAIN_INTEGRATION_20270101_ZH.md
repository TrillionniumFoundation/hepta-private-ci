# 最新上游集成状态（2027-01-01）

观察到的主分支为 private-ci `57c7b86a93a38bf70923f0cdc548aec957c2a6b6`、Runtime `0bbdc2fb99e967aa98a175a38a8288e3e91a4376`、Trader `a8711309425905e30945e14aac20390e74455d89`。private-ci 相对本轮科学 pin `5965ebe7f99e8214a2352b40e2cf7920cd7c9d06` 多 27 提交、157 路径；本轮仅定向审阅相关源与结果，不声称全 157 路径重新资格。

## Phase 数值后端

实际 `phase_belief_cell.rs` 新增显式 RustP32 / HiaP32B3 身份；HIA adapter 每步以 200 B 输入、72 B 输出返回完整 posterior/evidence/forecast。host 保留绝对 u64 时钟，只有已检查 elapsed/horizon 整数过 ABI。配置把实际静态归档和后端域绑定到身份；旧 checkpoint 不能改标签恢复为新后端。

该 step 的 activation 来自 forecast 的正负质量，prediction_error 是 ambiguity；ndu_digest 在这里绑定输入，并不在这个数值核里自动计算行动价值。该观察只约束这条函数，不推断仓库其他 NDU API 不存在。新测试文件未由本轮重跑。

## Gaussian 与 NDU 既有工作

当前 Cell 状态记录已包含 Gaussian 单入口的固定版本构建与有限实际运行，以及原 530 项中 529 通过／1 失败后的单项修补资格；其与新 Phase、锁文件的组合不能继承旧版本的全部资格。原记录还明确保留 calloc 失败 trap 的 owner 隔离缺口。

NDU 的 cohort2 原六项 ordinary module-guard 结果已由上游主审保全并通过；它闭合 tuple-to-list 诊断保留缺陷，仍未闭合原生产 compose 的真实新增／移除模块名失败。本轮没有重演这六项。

## 本轮新种子与上游旧诊断的关系

原两段 202701010900000–015 / 202701010910000–015 已在先前实际六 actor cohort 使用；新鲜性失败原件保留。新 v4 固定 202701030900000–015 / 202701030910000–015，18 科学文件在控制修订中逐字不变，实际完成 32 独立镜像对、64 条流及全部五方法。上游后来保存的旧种子 Gaussian 诊断与本轮新 seed 结果仍分开，不池化为同一个 prospective cohort。

实际质量、资源、完整负结果与剩余接线见 [CURRENT_RESULTS_20270101_ZH.md](CURRENT_RESULTS_20270101_ZH.md)。
