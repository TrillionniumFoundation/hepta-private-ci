# 第一稿到最终候选

父根source/七件与A_SOURCE_MANIFEST.json保持原字节，均为未执行的SOURCE ONLY第一稿。

1. binding.LIMITS增加executed_core_operations_per_leaf=8192；reference改从该唯一字段取门。额度未增，profile/receipt不再漏报。
2. 有限入口登记实际已开始案例及leaf/query前缀。第三叶失败不能把前两叶已返回查询写成未运行；原primary保留，prefix-accounting和cleanup只附次错。
3. compiler_snapshot单文件改用每遍剩余80MiB总额，移除未绑定实际最大文件的4MiB子帽；每遍80MiB、全局256MiB读预留、H512MiB、时间/输出帽均不变。原整个tracked树实际72,216,576B，每件仍完整SHA/regular/nlink1/no-follow。
4. decoder、machine、proof、receipt四模块与第一稿逐字相等。六原输入、image/source/区间、query构造和原公开服务/完整claim不改。
5. 最终合同显式声明代码在执行期间不可变且与可写result/stack分离是caller/loader前提；未增加实际映射观测或将该前提写成proved。

本修订不是失败后的重跑；两版均未import/AST/SMT/H执行。REVISION_02.patch仅为上述三个新源码文件的字节差分，文档另列。
