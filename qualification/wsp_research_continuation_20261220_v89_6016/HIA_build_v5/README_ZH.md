# Canonical Core 来源修订 V5：实际离线构建与有限资格

本增量修复原一字生命周期的字节来源绑定错误。实际 worker canonical Core 为 2,338 字节、SHA-256 `31afe1d55126f2d73348332b9592449cc01e994e70e9b83ea413c0fe23ee9f9d`；历史导出文件为 2,339 字节、SHA-256 `54c2d8e8d0d84e98e46b0a1ca93c6943fd6d67e8f82d2cadeb690882e1dd447d`，严格等于 canonical 后追加一个 LF。生产代码只改变固定 canonical 来源常量，不 strip、不接受两种摘要。历史导出原件单独保留，新增回归明确拒绝将其充当执行来源。

## 已执行结果

原 controller 权威 `succeeded / exit 0`，wall 474.55405371123925 秒；15/15 个冻结测试名与完整原 stdout 逐项相符，两个测试组的字节数和 SHA 也逐组吻合。范围为 11 项 measurement 来源/返回字验证与 4 项 cohort 接合、逆工件和质量边界。没有重跑 412 项或原 V4 全 18 项；原 V4 资格和更早失败继续独立保存。

独立二进制 123,485,424 字节，SHA-256 `d120c3e06ef5fdbf03159015ff8e17535c015745acb2dd6804399e2e11b3834f`，仅正常 file_info 核验，未下载或安装。构建来源前后检查通过，旧源码/二进制/配置写入为 0。本构建的真实 HIA、参数调用和模型运行均为 0，实际一字生命周期结果另行记录。

## 完整来源与复现边界

`SOURCE_STAGE_BUNDLE.zip` 是实际暂存的原始 224,124 字节闭包，SHA-256 `f57edeaad59ebd0b1c7a48142ff6bc7d22dce14fc367d0fe6b30adeae72b4a21`，35 成员包含 32 件完整 overlay 源/fixtures、原 build driver、完整冻结协议和索引。协议固定 hepta-runtime commit `588f31d4501e3f6b0a4aaa7e32ff57cd0beee0f1`、tree `4296da4b33b9e0b3c737d1c643cb73d63908d549`，保留 Cargo.lock 和 84 个编译期非 src 输入身份。`SOURCE_CANDIDATE_MANIFEST.json` 给出 overlay 到真实 Git 源路径的逐件映射；`source_diffs/` 包含相对 V4 的全部三份源差异。

采用固定 Cargo/Rust 1.95、原默认 features、2 jobs、dev opt0/debug0/incremental0，cargo test/build 使用 `--locked --offline`。进程上限为 2 CPU、8 GiB、nice 15、3900 秒；没有下载安装 Cargo 新依赖，没有复用或写入旧 target。固定 Git checkout 与输入获取按协议正常进行，因此不声称整套来源获取无网络。

`RESULT.original.json` 和 `finite_tests.stdout` 是完整实际字节，控制文件是权威终态的非秘密投影。本包不含私人 runtime 配置、凭据、旧 owner 或二进制。它不证明一字 HIA 生命周期、3,072 字接合、BA 范数、NDU 控制、模型质量或生产采用通过。
