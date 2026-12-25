# f7 证明消费与费用范围
状态：仅源码。七个义务尚未运行，旧 f6 证据的实际成功不代替新增义务。
## 顺序
先绑定原六输入、整个 f7、唯一61B调用窗口和未修改编译器来源。
读取并核验原33叶子文件及全部15个独立query/result；不重放其中任何Solver.check。
用独立 LeafTheory 实例解释原完整f6 Core，针对两个任意u64参数证明完整覆盖、无abort、
返回独立jam字公式、外部memory恰为原8字节结果写。此为第0个新查询，要求UNSAT。
只有该查询实际通过后，才建新的 f7 reference 与机器模型。
后六个查询为地址非空SAT、内存UNSAT、ABI UNSAT、覆盖和cutoff UNSAT、
返回/abort/observable memory一致UNSAT、双方循环不变式/无cutoff/无abort UNSAT。
结果保存每个原始query和独立result，接受的必须是实际返回值，未知或超时不准入。
## 局部来源与前提
复用原 leaf 六模块及 call binding/evidence 两模块；不引入 f12/f13为逻辑依赖。
叶子证明把f6机器和Core相联；新第0义务把同一Core和jam相联，不借任意UF假定循环终止。
完整source/solver首末身份门不变；主模型只执行摘要，不把child机器指令记入steps。
报告明确新f6 Core lemma查询1次、旧callee solver replay0次、child机器指令0条。
两个新解释器和其不变式观察的工作分别登记，不把符号路径数量当真实Native调用数。
## 上限的实际交集
Batch A 的模型总包给query字节上界2MiB；这里原QueryFiles仍有每文件1MiB硬门。
实际query生成同时检查两个上界，因此生效的是1MiB，不会写出第二MiB。
最终proof/receipt明确报告这个1MiB执行门；没有修改A文件或旧写入器。
原QueryFiles每目录40次/18MiB；最终入口仍需完整32MiB/64文件库存门。
七个主查询合计最多14个1MiB文件，最后deadline与真实H0/双EOF仍须满足。
main proof最多60秒，包含来源核查、建模、query保存及source/solver收尾，非每query60秒。
## 未完成项
这三件加A/B仍只是可审模块；有限反例、入口/完整freeze和实际派发尚待后续固定。
没有生成新image、编译新程序或改变installed/runtime/Final Native。
没有新增公共lowering准入、生产采用或硬件ISA证明。
