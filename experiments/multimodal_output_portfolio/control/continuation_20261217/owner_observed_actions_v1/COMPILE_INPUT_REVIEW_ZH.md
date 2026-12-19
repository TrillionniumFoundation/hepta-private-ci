# 编译输入缺失：原失败与最小正常 checkout 修复

## 原件与观察

本次只读审查针对 cache run 50304023397 / job 155165001753，不执行科学源或任何工程门。
原 ZIP 971966 B，SHA256 6ad30b2799308dd0b1c26cce1cfd0cf09eaacabeb0cb5bd2548f6ab775b4d99e。
本审从保存的原 ZIP 读取 gate/logs/23_just_test.stderr：115693 B，SHA256 84468409483368fecef5ab34f8105c03613853cb4f65d78047bb6e0fc304a542。
原编译明确在 hepta-fleet/src/module_catalog.rs:15 的 include_str! 报仓库外层 docs/modules/MODULES.json 不存在，随后 cargo 返回101。
ROOT 完整回收另确认 test 973.238秒、group_absent=true、没有JUnit、fix/fmt未开始；这里不把原checkout缺输入称为产品逻辑或新增cache测试失败。
ROOT_RECEPTION_V3 的完整187成员/CRC核验由ROOT完成；本审不冒领其完整接收检查。接收脚本早期路径假设错误与此CI失败分开保留。

## 固定两份原输入

|路径|Git blob|字节|SHA256|
|---|---|---:|---|
|codex-rs/hepta-fleet/src/module_catalog.rs|0790a39596629b0d042cd1a343688f9f1cb43400|14778|1372843a06d3aaefaad74b6adcd22a5720189e8f43f35cb59c26c336e6cd56fd|
|docs/modules/MODULES.json|e4a5965a06b0af917130bd929158e714684a91bc|60117|be10ee569a0a12c94631e0d5f25e5ee627b337369e8bccf5b75f236c98d444a5|

两件在 owner 新源 fc6733d6e51548528c5a2c9a9ea077eecc23f677 和 cache 原源 f6c34307bdd884b577783bac6e5617779eaaaae9 分别完整取回并核 bytes/SHA/Git 相同。
module_catalog.rs 本文实际完整阅读；MODULES.json 完整取字节和核身份，不声称逐条模块语义审计或已运行解析器。
只需补源码 checkout 的 docs/modules 与完整NUL tree观察范围，并把调用源/数据列为固定pins；不改原源文件、测试、cfg、预算或工具链。

## 关联路径的实际审阅范围

正常仓库搜索仅用于发现 include_str!、include_bytes!、CARGO_MANIFEST_DIR 相关路径；搜索结果不保证全仓穷尽。
对发现的71个Rust源在固定fc6733完整取回，共1586343 B，逐件Git/SHA/bytes记录在 COMPILE_INPUT_SCOPE.json。
这71件只审编译嵌入和路径相关段落；整文件取字节不等于完整语义审计，不计入全仓逐文件全文语义完成数。
文本扫描160个直接literal命中，其中159条目标归约于codex-rs内，唯一外部目标就是上述MODULES.json。
40处非直接形式保留完整命中片段：2条是CLI测试中的转义include字符串，1条sqlx迁移目录，1条include_dir资产目录，36条TUI frame宏拼接。
实际读取TUI frame宏固定十个目录及相关build路径；这些命中在完整codex-rs树内。bubblewrap构建目标为codex-rs/vendor/bubblewrap。
该范围没有发现第二个需要外层sparse目录的直接嵌入；这不是全Cargo依赖闭包证明，也不保证首次编译在既有时间预算内成功。

## 两个独立门的绑定

owner双crate门固定fc6733/base2bc2d45，原55针只加上述2针，成为57针990292 B。
cache修复门仍固定f6c343/basec3955df；原28针只加相同2针，成为30针758197 B，保留六个必要cache测试与原失败。
各自新RUN/event与工程目录独立；只有ROOT完成审阅后正常触发各自一次，不取消/重发旧任务。
旧owner、numeric或cache的成功/失败均不外推为另一source的通过。
全部工具及45分钟job/36分钟gate/2040命令窗口等不变；没有凭空扩预算。
真正验收仍取决于新源checkout后的完整编译、原JUnit、三阶段返回、原日志及真实后处理patch；postprocessed_content_tested仍false。

## 作者操作边界

只做Git读取、原件纯IO、文本路径检查、hash和create_blob/readback；没有AST/import、源码执行、编译、测试、H、tree/commit/ref写入。
