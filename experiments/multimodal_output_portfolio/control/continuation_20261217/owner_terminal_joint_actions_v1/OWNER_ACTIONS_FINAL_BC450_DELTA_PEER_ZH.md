# Owner Actions 最终绑定：独立增量静态审查

结论：相对候选审查 cdc4638dfa0adc45f7f2b74662e4f018c20563fa 与 JUnit 勘误 a429e749872c9a0f642d04ed9c66cc313c26b594，本轮集中增量未见剩余静态阻断。JUnit 路径阻断已在源码层闭合；实际运行及原件验收仍待 ROOT。

## 固定原件

- helper：ebc2f220ab1c1df7d21bfd4be126a7afc4a8a8a9，312 行 / 22,046 B，SHA256 bd214171cb86d7d84446c4e56f1d285598b1b2fa02f3bf9e28ec001a49f0649a。
- workflow：4da845e5a6e9819984e1b0b2d8b13dea7ad12612，113 行 / 4,663 B，SHA256 55e48233aeb7cc06469e14cb723a195f105c029a5c2c3b9f56c571c04e507604。
- RUN：be70feb01aa98161df224855b26923cda606107f，47 行。
- source bc450909458a68e53d38d0dfb5d0023eb1411456；tree 0e642cf1ad8d380185fccc7bc4794b7ee0ece056；base e8732f21ade84a250128a8cf9a8cb3cf168d1da7。

本审完整取得三个最终 Git 原件，读最终 RUN，并将 helper / workflow 与已全文审候选逐行作完整差分；没有运行这些源码。两个 engineering_sources 的实际 bytes / SHA256 与 RUN 精确一致。

## 核实的增量

helper 变化限定于新 source/tree、真实祖先距离门 13→19、28 针 / 5 Rust 范围、新增旧回归 testcase、两处 JUnit 路径、旧 XML 不存在门及原路径记录。其余代码保持原字节关系；workflow 仅两处固定 source 值改变。

28 针等于原 27 针加 loaded_tests.rs；原有 tuple 仅 Cargo.lock 补上预声明 SHA256，原 Git blob / bytes 不变，无源针删除。
独立从 Git 完整取得 loaded_tests.rs 的 f6481d1868e9930059e7317c2bfc586d37e6c7d2：11,137 B / SHA256 10a77c15e18aa4bced1acabec6d54c5e5f4cd1e6b47ba3138f2bfc8fd212c16e，与 RUN 全等。
独立完整取得 Cargo.lock 的 f6e76802cbc4c30923a7324a28086d9860588155：419,825 B / SHA256 7fb40fdd6a468b3fde0dd359b1740ffa945fcc8f2f5149e045102ed8cae2119a，与新增预声明 SHA 全等。这次核验不依赖转述旧 receipt。
loaded harness 的 Rust 修复行为由 ROOT 和 repo_audit_v2 的源审负责；本次补查只核该原件身份及工程门接线，不冒充行为测试。

retain_junit 与 finally 均改为 source/codex-rs/target/nextest/local/junit.xml，符合固定 nextest 0.9.143 源码。CARGO_TARGET_DIR 原隔离构建目录保持不变。
测试前拒绝预存的该 XML；实际读取后保留 origin 字段与完整 XML 原字节。要求原四个 owner testcase 和 distinct_process_load_changes_prediction_and_rolls_back_without_retraining 共五件，各恰好一项且无 failure/error/skipped。
nextest 原 retries=1 未删，不能把最终无 failure 的 testcase 等同第一次尝试成功；实际 XML 和原日志须共同保留。
前次 E873 XML 缺件及旧失败原件不被修改或补造；本 gate 绑定新 source，不复用旧门结果。

## 不变的运行与验收范围

完整真实 workspace、source tree pins、完整 NUL diff/owned guard、独立目录、固定工具链、显式 RUSTC、真实 test→fix→fmt 和各阶段原日志/returncode 均不变。
命令窗口 2040 s、test 1200 s、fix 600 s、fmt 120 s、cleanup 2 s、final capture 90 s，外层 step 36 分钟 / job 45 分钟保持不变；无物理内存或 CPU 配额承诺。
未确认进程组消失就置 unsafe_group 并跳过后续命令的逻辑不变；最终 publication / GitHub 硬取消边界同原审。
postprocessed_content_tested=false 与 production_authority=false 保持；fix/fmt 后的补丁尚未测试，须 ROOT 审查后另行决定。
19 个真实祖先和 API compare 176 entries 是协作者的实际 API 证据，本审未再次独立 compare；运行时仍要求固定祖先和全树五 Rust/owned 门实际通过。

H=0；workflow 触发=0；AST/import/测试/编译/fix/fmt=0；模型/科学/训练=0；Git tree/commit/ref=0。这里只进行原件读取、字节/哈希/差分核验与审查文件保全。
