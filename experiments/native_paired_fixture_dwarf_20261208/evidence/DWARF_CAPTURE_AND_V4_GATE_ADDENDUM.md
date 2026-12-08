# 默认 fixture 的链接捕获与 v4 字节门

本附录保留原 `DWARF_COMPRESSION_CONTRACT_V3.md`、v3 源、原失败回执和原比较器。它记录实际发现与已审阅的 v4 判据，不追认 v3 为通过。

## 正常构建与同对象对照

正常 Cargo 命令为 `cargo build -p codex-hepta-supervisor --bin hepta-supervisor-paired-fixture --locked`，原默认 profile、features、优化级别和 debug 等级不变。仅 fixture 的 Cargo build script 和 Bazel 同名 binary flags 配置调试节压缩。审计阶段使用 LLD 官方 `LLD_REPRODUCE` 环境变量捕获实际输入；不替换 rustc、cc、链接器，不使用全局 RUSTFLAGS，也不手工改写 ELF。

原 v3 构建 exit 0，56.576998086 秒；Cargo 实际产物为 95,142,160 字节，SHA256 `890e4e74f2213892d5f3dd05d0c0b18c0acccc1a0e6d65df287cbf137f07b001`。捕获 tar 为 1,318,586,880 字节，SHA256 `14a69cda63147f907793df8eb0aee565a746875f1f04fbb515d4f48bc7773510`。原响应文件为 96,026 字节，SHA256 `af2e8fbfdd61c0812302ca572cda2666162fc9a1d33b23833119563d2a3d6229`。

LLD 将等号形式规范化为两个 argv：`--compress-debug-sections` 与 `zlib`。原捕获 helper 在构建完成后仅因字面字符串断言失败，原回执 `652e6636d89bf4cda0a6efddc6676f571ecc9288d5875fe059371754df71eda0` 保留。之后只读取原 tar、逐一校验解出的输入，以同一 rust-lld、同一响应参数做两个链接：压缩重放只改变输出路径；未压缩对照再把唯一压缩参数值改成 `none`。压缩重放的整个 ELF 与 Cargo 产物 SHA 相同。实际输入清单、完整两次 argv、每个输出与日志的 pin 保留于远端 `dwarf-compression-v3-paired-link`。

## v3 实际严格失败

原比较回执 `d25118660c59c4e7264264d5f092c63d2b80a40184ca5f727db5583f65b30f4a` 覆盖完整 45 节、31 个 ALLOC 节、9 个压缩调试节。9 节解压后合计 220,559,700 字节与未压缩对照逐字节相同。全部机器代码、普通 ALLOC 数据、符号与字符串节内容相同；GNU build-ID 的 20 字节 descriptor 不同。另 `.debug_aranges` 的原 `sh_addralign=16` 变为压缩 `sh_addralign=1` 和 `ch_addralign=1`。这是真实调试元数据变化，不能表述为完全保持。

原比较器还含两项过强的表示要求：假设压缩节的 `sh_addralign` 必为 8，以及对包含 ELF header 的 PT_LOAD 全字节比较时没有允许已经明确移动的 `e_shoff`。它们的原失败也保留，不改原回执。

根审阅通过 GitHub 取得 Rust LLVM commit `1cb4e3833c1919c2e6fb579a23ac0e2b22587b7e` 的实际源码。`OutputSections.cpp` 先将待压缩节的 alignment 设为 1，再把这个值写入压缩头；`Writer.cpp` 从整个最终输出生成 build-ID，因此压缩会自然改变该 descriptor。精确源码审阅另见 `audit/NATIVE_DWARF_EXACT_LINKER_ROOT_REVIEW_V1.json`。ELF gABI 的 `ch_addralign` 描述了解压后数据的要求，故不能把 `.debug_aranges` 的 16→1 当作完全不变。

## v4 的正常构建候选

在原 fixture 专属 `--compress-debug-sections=zlib` 后追加 `--compress-sections=.debug_aranges=none`。只保留八节压缩，唯一原 alignment 为 16 的 aranges 节保持原样。两选项在实际 rust-lld `--help` 和同 commit 的 `lld/ELF/Options.td` 中均存在；后者 SHA256 `abae4a73daad9866cb3eea5cadce4b0d99332783ef5fbaa28c79dbb282933d1d`。其余五个候选源文件逐字节不变，完整生产请求/响应类型、handlers、全文件 SHA 验证、五对进程及原 60 秒门不变。

v4 必须重新正常构建并捕获自己的原始对象文件。不得用 v3 编译输入冒充新构建。随后仍要求压缩重放整个 ELF 与新 Cargo 产物相同。

## 精确解释门

原严格比较结果保留；新解释门只允许以下两种表示变化，并记录实际值和字节位置：

1. ELF64 header 的文件 offsets 40..47，必须恰好编码各自已解析、范围正确的 section-header-table offset `e_shoff`。其余 ELF header 与全部 program headers 仍相同。
2. GNU build-ID note 内类型、名字、长度、地址和对齐均相同的 20 字节 descriptor。必须来自相同原 `--build-id=sha1` 配置的正常链接，而非强制固定、删除或事后修改。完整两个 note 原字节保留。

所有其他 ALLOC 内容和 PT_LOAD 内的字节（包括 padding）逐字节相同。`.debug_gdb_scripts` 属 ALLOC，不能纳入非 ALLOC 调试节例外。`.debug_aranges` 必须没有压缩标记，并保持原内容和 alignment 16。其余八个实际压缩节必须保留原解压内容、长度及原 `ch_addralign=1`，解压器须确认完整 zlib EOF、无尾随数据且无未消费输入；全部非压缩节、符号表、字符串表与节人口也保持原样。

只有实际通过该门后才运行原三个针对性 `just test` 检查。build-ID 例外不改变生产全文件 SHA：测试仍对实际压缩后的完整程序执行原有所有内容哈希和 release 校验。

## 原始资料

- Cargo build-script bin-specific linker arguments: https://doc.rust-lang.org/cargo/reference/build-scripts.html#rustc-link-arg-bin
- LLD reproduce interface: https://github.com/llvm/llvm-project/blob/main/lld/docs/ld.lld.1
- Exact linker options: https://github.com/rust-lang/llvm-project/blob/1cb4e3833c1919c2e6fb579a23ac0e2b22587b7e/lld/ELF/Options.td
- Exact output section implementation: https://github.com/rust-lang/llvm-project/blob/1cb4e3833c1919c2e6fb579a23ac0e2b22587b7e/lld/ELF/OutputSections.cpp
- ELF gABI compressed sections: https://gabi.xinuos.com/v42/elf/03-sheader.html
