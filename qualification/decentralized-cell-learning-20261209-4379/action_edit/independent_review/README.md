# Independent action-edit review

本目录保留原冻结 Q24 动作合同的比较审阅、严格数学见证、整数构造及其原件。**整数 Linf 全局最优值为 11,442,199 Q24 单位**，可行上界与对所有整数更新成立的下界同值。原生 materializer 的 6 个进程已完成，新 head 为 `0148cfab853b8cdefadba843c7eb1cc695a8d01a16f96baaa34851a080954cbf`；原/新全部 16 个 router 输出与独立整数计算对应。

该结论只覆盖原 parent、原 16 个已经暴露的特征点、原 mask、15 个 guard 和 1 个 target。最优见证触及原 guard/margin 边界。**新增 r=32 feature-box 合同属于另一个更强问题，本目录没有声称它的最优性或鲁棒性。** 没有新泛化数据、teacher、encoder 或模型训练。

## 入口

| 文件 | 内容 |
|---|---|
| `INTEGER_OPTIMUM_PROOF.zh-CN.md` | 当前整数最优性证明；保留第一次 60 秒 UNKNOWN、固定面解析失败、11 次构造与 SAT 验证的区分和成本 |
| `COMPARISON_REVIEW.zh-CN.md` | 原比较与连续 LP 阶段报告；其中 78 格区间是保留的历史阶段，已由新证明闭合 |
| `EXACT_PRIMAL_DUAL_WITNESS.json` | 全部充分/必要 LP 有理数向量、乘子和独立复算 |
| `INTEGER_SEARCH_RESULT.json` | 按预先冻结顺序的全部 11 个整数构造尝试 |
| `OPTIMAL_REQUEST.json` | 完整原始新请求，SHA-256 `08fdaf7605b1cb3b8cf11f00e9c000e00c577b3805800f58d1f0f31f5c22841f` |
| `SMT_FULL_QUERY_UNKNOWN.json` | 初次完整 SMT 查询的原始 timeout/unknown 结果 |
| `SMT_FIXED_WITNESS_SAT.json` | 固定 64 个已构造 delta 后的 SAT 原结果；仅作可行性验证 |
| `INDEPENDENT_SMT_MODEL_REVIEW.json` | 无 Z3 解析器对 495 条 SMT 断言和完整 head 的独立复核 |
| `NATIVE_MATERIALIZER_READBACK.json` | 绑定相同请求的实际原生进程/路由回读摘要；完整原生材料由相邻 materializer 交付 |
| `FULL_REVIEW_EVIDENCE.tar.xz` | 67 个完整逻辑文件的无损归档，含四次 paired solver、六组 Adam 原记录、执行源、冻结协议、原查询、模型和工具回执 |
| `ARCHIVE_MANIFEST.json` | 每个归档成员原路径、完整字节数及 SHA-256；归档有独立外层身份 |
| `executed_sources/` | 实际执行的研究源，保留原字节和原 SHA；历史脚本保留原环境路径 |
| `verify_review.py` | 可搬迁、只读的离线复核入口 |

## 离线复核

需要 Python 3 与 NumPy。复核入口以临时目录安全展开归档，验证每个完整成员身份，重建相同 A/b/c/bounds，复核四次 raw solver 解、精确 primal/dual witness、原整数下界、新整数候选、495 条 SMT 断言及 16 行实际原生回读。它不启动优化器、网络、模型或原生进程。

```sh
python3 -B verify_review.py
```

归档是对完整逻辑文件的一次确定性 tar.xz 包装，没有切片，未修改 blob 门或 allowlist。当前归档为 282,560 字节；完整请求为 441,849 字节，均低于原 512,000 字节门。所有原文件的独立 SHA 保留，压缩包的外层 SHA 不替代成员身份。

本子目录是资格材料。顶层交付的统一 `SOURCE_MANIFEST.json` 由合并其他 action-edit/materializer 组件后的整体验证步骤更新。
