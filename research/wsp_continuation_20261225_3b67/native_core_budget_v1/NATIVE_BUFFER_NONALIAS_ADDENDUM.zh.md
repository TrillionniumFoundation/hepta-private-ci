# 官方 borrowed-buffer 路径的完整非别名来源核对

本追加说明读取完整 Git 原件后补闭旧 reference 准备中尚未展开的 native allocator 来源；不重写旧冻结证明，不执行 native 或 Core。

来源 commit `4c1b7b8775acbbf4d68b36a42a313bb3a362e7a3`：

- `hepta/hia_agent_runner.py` 23425B，SHA `1d2961b04d8d49d3bacd0cc568710bf9004a52fa8e934c8be6af1f6e95e174e1`。
- `hepta/hia_agent_buffers.py` 8823B，SHA `e71239529e0900c2efed0cbeecfacb308690de2b46bdcef4f7b122d3bf5695b3`。
- `hepta/hia_program_runtime.py` 30899B，SHA `db118314608168799a0d2c1210cec04ba38981a329e8da6cf4debcd07b267aa0`。

## Native child

`run_native_batch` 只接收 byte snapshot 描述，不接收调用者地址。对每个 `(case_index, argument_index)` 创建独立 `buffer-i-j` 文件，使用 `open("xb")`，每个路径仅由本次私有 temporary directory产生，权限0600。空snapshot也分配1字节 backing，传入ABI的逻辑长度仍为0。

child `_run_request` 按已绑定signature为每个borrowed argument分别打开这个文件，使用 `O_NOFOLLOW|O_CLOEXEC`、核 `fstat.st_size==max(1,len(initial))`，再分别调用 `mmap(..., MAP_SHARED, PROT_READ|PROT_WRITE)`。这里没有 `MAP_FIXED`，也没有映射子区间或caller给定虚址。每个返回mapping仍保持live并保存在同一case的`mappings`列表，直到所有重复调用/完整字节观测完成才逐一close。关闭文件描述符不释放mmap。

因此，在正常Linux mmap的“新mapping不得覆盖仍live的mapping”语义下，本次call的各buffer得到不同且不重叠的live虚址区间；不同文件的完整backing也不共享。本次无零长度区间混淆：即使逻辑长度0，物理mapping仍长1。`ctypes`从各mapping提取地址，参数交错为`address,length`，不经JSON数字传递指针，也不允许用户使两个argument引用同一个文件或mapping。

每次warmup/repetition均从该argument的原始bytes重置自己的mapping；返回后记录所有readbuf/mutbuf的完整SHA和长度。readbuf变化导致mismatch。parent在owned child终态且process group不存在之后，从自己创建的文件读回完整bytes，并要求native报告的buffer记录与实际post-exit snapshots一致。真正trap/kill保留实际已写字节，不假定“错误则没有写”。

## Core adapter

`reference_observation` 对每个borrowed argument新建独立`bytearray`与`_Owner(-index-1, ...)`，再新建`_View`。negative ID不能与VM allocation ID碰撞。`_Machine.report`从实际root对象检查：active、exact bytearray类型、root对象身份互异、owner id互异、data对象身份互异、都不在VM-owned allocations中；它不接受调用者声称的alias表。

外部root不计入Core heap，但仍作为实际live roots加入loan backing检查。正常返回要求本地loan清零、外部views仍live，readbuf原字不变。这个合同与LDL的三个external buffer不别名假设一致。

## 限定

证明只适用于这个source-bound官方parent/child与Core adapter路径，并依赖正常Linux mmap/ctypes语义。任意人在外部直接调用raw native地址、手工伪造C ABI指针、替换runner或混用未经该边界管理的地址，不继承该非别名结论。它也不是整个编译器refinement证明；必须把 actual native/Core全字比较与本来源边界一起保留。

本次预算overlay没有修改snapshot创建、mapping、地址、reset、close或post-exit读取代码；只给reference模式增加显式预算字段及校验，native mapping路径原字保持。
