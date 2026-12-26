# V8 发布矩阵的 Cargo feature 修复

产品提交：`ae3eabdeea4cd5cb2df8d5667d0cbff3ff7c4862`，父 `d4ea41d2a699c53ae3bae08c78a309ea083b944b`。仅 `.github/workflows/v8-canary.yml` 一行：Cargo smoke 显式 `--no-default-features`，sandbox=true 的既有分支继续加 `--features sandbox`，使两个发布变体与各自链接库匹配。

在独立 Pocket4 checkout 中直接提取并执行修改后的原 workflow bash block。Linux x86_64 的 release 与 sandbox 官方 150.4.0 archive/binding 各通过原六项测试，包括 `sandbox_feature_matches_linked_v8`；原默认 debug/assertions 保留。两次实际 Cargo 编译分别 34.969259308s 与 34.870161997s，整个 smoke 71.634694271s。随后 scoped fix 10.435667093s、fmt 0.464670241s，均 exit0；格式后没有重测，十一项源与额外 toolchain pin 保持不变。

`SMOKE_RESULT.json` 的 `new_source_builds=0` 专指未本地编译原生 V8/Bazel 源码。这里实际执行了两次 Cargo 构建/测试。官方已发布 native archive 的验证不能替代远端源码矩阵：d4 的八个构建在 BuildBuddy capabilities/main-repository mapping 阶段 exit37，原始完整日志另见 `../ci_v8_d4_originals_v1/`。

本目录保留29份原执行材料、原发布校验和、六份实际 runner、六个权威终态和根复核。大 archive、生成的绑定及 Cargo 缓存继续留在原路径，具体大小/摘要/官方 URL 在原 RESULT 和 ROOT_REVIEW 中。sandbox 官方对引用前一已发布目录。这里没有新增测试案例、修改原断言或触发学习/细胞实验。
