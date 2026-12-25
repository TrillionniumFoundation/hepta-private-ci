# source_v2：NPY 布局接合与四个固定格式案例

原始25输入和七个固定终点不变；评分、运行库、输出和所有资源帽不变。此修订没有运行模型、导入候选、解析候选AST、执行H、写宿主或写Git ref。

首稿 CORE_INDEX 为 042bf3af3beac3afcb42267fb065a52026941f19，SOURCE_MANIFEST 为 9091a1ec72b44ca2457f4b72c38174a9f9f4c032。它们永久保留；Root确认尚未物化/执行首稿。最终源码使用新的 source_v2 目录，输出仍为尚未使用的 run_v1，避免把两套源混称同一次freeze。

## 精确变化

原 common.arrays 用 np.load(..., allow_pickle=False)[name].copy()，可解释合法C/F布局，并以默认C顺序复制。首稿额外要求 fortran_order=False，会误拒合法F布局。新decoder要求：

- header恰有 descr / fortran_order / shape 三键，flag的type必须是bool。
- descr必须原样是 <f4、<f8、<i8；不接受native别名、反字节序、对象或结构dtype。
- shape必须tuple，维数至多3，每维整数和元素乘积均在原上限；payload字节必须精确等于元素数乘itemsize。
- 由flag选择reshape(order="F"或"C")，再copy(order="C")；不接受额外strides或任意步长。

ARRAY_LAYOUT_DELTA.patch 对首稿decoder完整逐字正反重构。ENTRY_LAYOUT_DELTA.patch 对首稿入口只接source_v2、格式资格及其成功门；ENTRY_DELTA.patch 仍提供对原sameμ父入口的完整变更。

## 四个固定案例

1. layout_cf_matches_np_load_copy：固定2×3矩阵，C物理序为1,2,3,4,5,6；F物理序为1,4,2,5,3,6。核真实NPY标志、旧np.load.copy及新decoder最终C字节三者相同。
2. layout_flag_requires_bool：flag为整数1，指定拒绝plain_numeric_NPY_header。
3. layout_stride_metadata_rejected：多出strides键，指定拒绝plain_numeric_NPY_header。
4. layout_payload_length_exact：六个f64 payload少1字节但ZIP目录/CRC真实成立，指定拒绝exact_NPY_shape_payload。

资格只生成5个固定小NPZ（合计≤8192字节），共享原256成员/16MiB解压账本。两次旧表达式只读BytesIO，不读取另一个真实数据集，不形成模型。预期一正例、三指定拒绝；这不是已运行结果。全局时限在指定捕获之外，任何其他错误保留为首错。正常source读取新增1个文件的两遍，128变130，仍在192次/32MiB。

同一请求只在四例完整成功之后加载七份固定权重并完成原119批评分。记录仍严格区分格式资格、历史16资格、本次数值环境和未来实际H，不能用任一层代替其余层。
