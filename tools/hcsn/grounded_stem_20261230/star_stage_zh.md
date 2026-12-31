# 用独立目录装载 520ed306 权重

[推理实现](star_isolated_zh.md)依赖两个仓库。这里的[组装程序](star_stage.py)在本地只读源码，新建输出目录，不需把外部模块写进现有工作树。通过 GitHub 对照 65 个研究仓源码和数据对象、26 个 Hepta 对象，Git 对象逐个一致。固定输入来自 [hepta-private-ci](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/f46740401b0dc7149fc086acf8b55bf98669340c) 和 [Hepta](https://github.com/TrillionniumFoundation/Hepta/tree/809f3523b585a33f2229db941de052cce9b35be8)。组装器本身在前者之后加入，需用含本文件的研究分支。运行时以[91 个对象的 SHA256 表](star_stage_files.tsv)为准。第 92 个文件是研究目录随附的 HIA 清单。

实验系统是 Linux x86-64、Python 3.12.16、NumPy 2.3.5。现有 HIA 插值组件用预置并核对摘要的 Linux 动态库，需要可执行临时目录。权重压缩包只含 star_isolated.bin 和 SHA256SUMS，不包含源仓。以研究分支为当前目录，VM 是独立 Hepta 固定版本的根目录，WEIGHTS_BIN 是取出后已经核过摘要的二进制绝对路径，RUNTIME 是不存在的新目录，且上级目录已存在。

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
unset HEPTA_REPO_ROOT
src=tools/hcsn/grounded_stem_20261230
python3 -IB "$src/star_stage.py" "$VM" "$RUNTIME" --serve
printf '%s\n' '[[["customer","Room for two."],["agent","Your ticket is confirmed."]]]' | python3 -IB "$RUNTIME/$src/star_load.py" "$WEIGHTS_BIN"
python3 -IB "$src/star_stage_check.py" "$VM" "$WEIGHTS_BIN" | cmp - "$src/star_stage.json"
```

若需要完整复核，另选新目录，去掉 --serve，再执行该目录中的 star_load_check.py。完整目录 92 文件共 762,613 字节。用空白目录测试已与 [原收据](star_load.json)逐字节比对。

精简推理版不复制 star_load_check.py、star_bank.json 和 star_vectors.json。只保留 star_isolated.json 的模型标识、行号和比例，以及 meta_physical.json 的旧动作回归信息。没有 STAR 统计、子表数位或参考概率。原文件先逐一核准再裁减。精简目录 89 文件共 650,752 字节。独立进程使用新的临时 HOME、受控环境变量和只读模型，64 个前缀的 128 个概率与外部独立表一致。核对程序在子进程返回之后才读取对照。对已存在目录、缺失依赖的测试也通过。[验证结果](star_stage.json)只描述此输入域的可复现能力。
