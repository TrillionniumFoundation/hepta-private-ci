# Terminal attempt whole-Agentd 工程门独立静审
状态：PASS_STATIC_WITH_ACTUAL_EXECUTION_REQUIRED；没有执行候选或触发 workflow。
## 精确绑定
helper c68890ff41ecc7ae0737cdaff7394809f94fdf04（376 行）、workflow 8c4306a9825c8dcbbb1a700f7d70698ec814c080（114 行）；
RUN 6d05d7e3968f781367ed3262863bb7ff976b969f、协议 a7e9eb70911e81ffc91bb8db9666afe82ffebfa6（72 行）；
精确差分 ed359ed0fd2ad3abcd6901878e7aa3af980bf72d。
产品 aeea160d0d9070dc733fea2496d15cb8d928bbb7 / tree 8f54a4775a308bfee311f58c44e4ef1d1e839ec8；
base 856d7e28dbc5bc5a542535f05688f4f2808e360e。未来工程 event 与产品 source 必须不同且各自绑定。
## 实读与独核
完整读 376/114/72 行及 RUN；实际取回旧 helper446549 和 WF effe7，19 helper 块、9 workflow 块逐字重放均与候选相同。
13 个声明保留的生命周期/保存/运行/快照函数独立按原文本边界提取，全部逐字相同。
独立 JSON 核 78 唯一路径/1,193,634 B；旧 68 路径全保留，59 原三元身份同、9 更新、10 新增。
16 变动 Rust 的 pin 均逐项对本审已持有的 Stage1/config 最终源文本重算 bytes/SHA256，相等；两工程源也核相等。
未重新读取所有 78 个原文件，更未把 pin 表核对称为完整编译依赖语义审计；实际 Git tree/祖先/完整 NUL diff 的最终证据仍由运行产生。
## 行为与资源判断
完整原 workspace/.cargo/docs/scripts 保留；CLI 在同 source/target 先实际 build，核完整二进制身份和 --version，再传 CARGO_BIN_EXE_codex。
源/工具/runtime override 拒绝、短独占 /tmp 目录及单 build/test 线程不改；没有从 shell 取另一 codex 或改 Rust 产品语义。
实际命令仅 whole codex-hepta-agentd；不按新用例过滤，不另跑 Bellman unit suite，不索取已移除的六 numeric 行。
旧三个叶加 Stage1/config 九个叶，共 12 个只接受各唯一实际 JUnit 叶；全 XML 不得含 failure/error/skipped，整命令也必须成功。
总测试数留未知，不把 nine/12 个必要叶当完整测试数。既有 retry policy 保留，最终通过不声称所有重试尝试成功。
90 分钟 job/79 分钟 gate，4500 秒共享命令窗口；build1800/test1800/fix600/fmt120 与余时共同取小，清组2秒。
finally 的另90秒快照/二进制观察保留；总4590秒小于4740秒外层，但不声称每次 Python hash/fsync/发布都已有独立硬期限。
任何超时或 group_absent 不确定阻止下一命令；正常 fix 非零仍保存变化并可 fmt，最终 gate 不通过。
逐阶段源快照、完整日志/JUnit/最终 diff 保留；硬取消可能没有末 receipt，完整原件接受需 ROOT 后续核验。
fix/fmt 仅 Agentd src/*.rs，postprocessed_content_tested=false；后处理差分还需审，不能继承前处理测试身份。
## 本门不解决的项
这是已发布 Stage1/config 的首次工程门，不覆盖后续显式 V2 容量或五入口 caller 迁移。
现阶段 all_legacy_training_migrated=false、只读恢复、未知成本不补零、原错误/部分 work、DENY_ALL/owner 授权边界均保留。
没有使用新科学样本、模型、AST/import、编译/test/fix/fmt、H 或 Git ref；唯一触发与实际结果解释归 ROOT。
