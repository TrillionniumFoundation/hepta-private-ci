# 新增 Rust 源根和完整清单复核

固定目录版本 [51d8777](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/51d8777c37e068140a5a155cfd788a5b8b50add8)。以 [e7406e5](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/e7406e536f2317d94cd8dd39563d96cc0d19ce53) 为恢复点，递归读取研究目录的 1,659 个文件，按 Git blob 比对全匹配，再逐次整合其后的新增文件。GitHub 连接器有时在引用更新成功后的第一次读取仍返回旧头。遇此情况先检查已建提交及分支头，未重复发布。

旧验证器将 [世界模型九份 Rust 依据](predictor_revision_main.sha256)的相对路径拼到了本研究目录。实测在 metric_kind.rs 处找不到文件。改用独立 predictor_main 源根，默认指向当前源码根，另可用命令行显式提供 [31c959d1](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/31c959d1f5e25e6bd8399aba1e321dad7fbd489d) 工作树。本次按该提交取回九份源码。既有 139 个清单指纹逐项保持，补钉 54 项，使旧的漏读与删除不再静默通过。新文件的通配复核仍然开启。

在上述版本复核了 193 个清单、2,051 行，跳过 0 项，所有旧批次的汇总断言通过。条目含跨清单的重复引用。后续提交若增加清单，自动扫描数和条目数会增加。另以 [根路径单测](test_release_roots.py)检验空树、改一字节和上层指纹漂移均被拒绝。未重新执行每一件历史大规模实验。清单完整与角色晋级分别判定。

|参数|来源与根目录|
|---|---|
|vm|[Hepta](https://github.com/TrillionniumFoundation/Hepta/tree/809f3523b585a33f2229db941de052cce9b35be8) 根|
|v11|[Hepta](https://github.com/TrillionniumFoundation/Hepta/tree/da1756d9ee9a7b60e6418c8b63ab43edc07a093d) 根|
|miniwob|[MiniWoB++](https://github.com/Farama-Foundation/miniwob-plusplus/tree/9817e4c9618092f2db8962e13690ed718d3f4db8/miniwob/html) 的 miniwob/html|
|roles、decision|[原始角色版本](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/cd79f5edd17f6e50c24c00702c6d1b12644d28ad) 的 codex-rs 和包含它的根|
|math|[固定数学包](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/9665106b544c28e3c32345b34993aaf3250e19b0/research/ndu_portfolio_continuation_20261229/continuation_moment_residual_v1/science_repo) 根|
|predictor_main|上述九件 Rust 依据所在的根|

```sh
python3 -B test_release_roots.py
python3 -B verify_release.py --vm "$VM" --v11 "$V11" --roles "$DEC/codex-rs" --decision "$DEC" --math "$MATH" --miniwob "$MW" --predictor_main "$PREDICTOR"
```
