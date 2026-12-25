# v5：只使用已物化 owned 依赖快照

v4 实际 H 1a2ab243d8b-d253-228ae 为 exit 1，完整/持久/终态与双 EOF 413/0 已由 Root 收齐。RESULT 3653915 B / 589e507fddaded699004b95ed5a55f26ddae5560c63a692c830d295170be6617，发表于 fb3fac11d788573a81a4dc669ab58d8f65df659c。

首错是个人 fiat-crypto-0.3.0.crate 不存在。owned 副本仍完整为 600542 B / 64cd1e32ddd350061ae6edb1b082d7c54915b5c672c389143b9a63403a109f24；本轮两次原生完整 SHA/metadata 相同，原 CACHE_MANIFEST 完整全文 pin 相等。原 v4 首遍 owned49/personal48/十对，个人第49次只尝试未返回；28 个历史 drift 均保存。末遍在 cache_first_pass_must_be_complete 拒绝；五 phase 全 not_run，不是 Rust 编译错误。

Root 批准以已物化的 owned 快照作为本次当前输入。v5 删除的是个人原文件当前正文读取，不能删除或跳过 owned 项。1278 原 bytes/SHA、十对 hardlink、唯一 LICENSE 和所有旧 target 继续核。原个人 source/stamp 仅作历史，personal_current_read_attempted=false，当前观察 null；不吞 missing、不伪造当前 stat。

配置实际观察包括两个原项目 Cargo config 和十份 owned Git config，共3495 B，首末全文相同。根 Cargo config 347 B 只设原 SQLite 编译旗标；codex-rs config634 B只设原 Windows target flags。五个 db config 是原固定公共 URL；五个 checkout origin 为 owned file URL，全部没有 include/includeIf。29 个固定额外 config/alternates/http-alternates/commondir 路径逐一原生查看为 Path not found。历史观察单独保存；新运行在两遍各重做同一有限门，不能假定目录永不变化。

v5 仍依赖原固定 Rust 1.96.0 与系统工具；CARGO_HOME/target/cwd/env/offline 从原 build owner 保留。只证明声明的正常依赖寻址不借个人缓存，不扩大成任意第三方 build script 的 OS 级隔离保证。四个原 manifest 的 missing 档案仍保持 missing；如实际解析需要，必须由原 --locked --offline 真实失败，不回退补料。

原 v2/v3/v4 源、实际失败、费用、probe、旧 targets 均保留。当前源码未运行，未声称构建或八例通过。
