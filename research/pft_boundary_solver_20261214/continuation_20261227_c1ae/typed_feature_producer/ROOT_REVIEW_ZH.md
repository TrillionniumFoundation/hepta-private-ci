# 原 hidden 特征生成链：根端静态审查与冻结范围

日期：2026-12-27。本记录在新增 96 行数值资格执行前写入。

已逐读五文件产品 patch、两个 Python 资格入口、真实 Rust 资格 main、19 项新增拒绝检查、PROFILE、VERIFICATION_PROTOCOL 及编译入口。原 16 项拒绝源保持字节不变。未发现阻断此冻结版本资格执行的问题。

## 本次实际变更

产品 patch 仅追加 361 行，增加原始 F32 hidden 经原 F64 basis、两次归一化后形成的不透明特征类型，并将该类型接到真实 correction forward。Agentd 组合 helper 从实际 feature document 解析 basis 身份，加载时对齐独立 checkpoint pin，再走已有参数分片加载器。生成的 features 就是用于该次 logits 的对象；文档、basis、hidden 和 correction 的身份均可追溯。

加载时增加 checkpoint 交叉检查，避免等到第一次 forward 才发现错配。原有直接 phi 接口继续存在，生产 caller 迁移需要另行完成。该补丁没有证明输入 hidden 和 base logits 来自同一次在线 backbone 执行。

## 源码与编译核对

- 产品 patch SHA-256：331d62e2820818b6902a5b793090647c26247c5bcc46292be158dcfe6878f8d7。
- SOURCE_MANIFEST：b8659f564c81f0eb95951583048f87114c21dee18f934036140a39c0ac9a8acc。
- PROFILE：6d4bc6086d9d59a727da5133c44e9e4b603e7ad79e886fad7b28982ddcad117d。
- VERIFICATION_PROTOCOL：4ad4f4ae9e0c01187ea8ee04eb83b326a1818a9834171c45923546f84d23d673。
- 编译二进制：4d2f09e9c431b1561d43fd5801ec612a951217a67c039c50075cf2e90037e687。

根端核对原交付 manifest 的 31 个文件后复制完整 32 文件包；运行 git apply --check 后应用五文件 patch。应用后的六个产品源身份（含未改的原 shard adapter）与 25 个资格输入均通过 SHA-256 核验。

根端 checkout 为稀疏工作树。首次要求直接读取全部 301 个 crate 文件时，检查停在缺失的 hepta-infer-core/BUILD.bazel；产品 patch 和包复制已经完成，没有再次应用。后续检查确认本地可见的五个 crate 文件与 manifest 一致，其余 296 个未物化，不能称为根端已逐文件读回。Git 对象树比较确认从编译基线 bc2c16c9cfe96243f9ced3a86713308428c833cb 到当前父提交 efddbc661cd6f71fb9f49845b5c2cca01fc9b101，四个 crate 及原 Agentd shard adapter 无变化。ROG 实际构建中的 307 个输入核对另有 [COMPILATION_INPUT_BINDING.json](provenance/COMPILATION_INPUT_BINDING.json)。冻结后的数值入口还会重新核验完整来源与编译输入，不依赖根端稀疏文件存在性。

真实编译的范围为四个 crate 加两个实际 Agentd helper；完整 actor 依赖图未构建。Rust 1.100.0 编译已完成，退出 0；未对仓库声明的 1.96 工具链另行执行。编译、准备失败、资源及二进制身份保留在 [COMPILE_ONLY_RESULT.json](provenance/COMPILE_ONLY_RESULT.json) 和来源文件中。

## 固定数值判断

唯一一次新增资格使用原 64 行训练和 32 行保护 hidden、原 basis、原两个 B200 参数分片、原 base logits、原缓存 phi 及上一轮完整 NumPy logits 基准。phi 容差 1e-12、全部 4,829,184 个 logits 容差 1e-8；旧 16 项与新增 19 项拒绝检查和三个归一化分支 fixture 都已冻结。

这项执行用于跨语言功能与工件消费核对，不新增独立样本、不重新训练、不访问新验证数据，不建立语义质量或去中心化速度结论。运行前须发布源码并核对准确 commit；任何失败保留其原值和成本。
