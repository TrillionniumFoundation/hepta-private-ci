# B2 固定八项元数据资格：V3R2 独立静态复核

结论：**GO_STATIC_WITH_LIMITS**。原 V3 的确定性缓存导入阻断已由 V3R2 的精确源码缓存回退修正；本次未发现新的执行前阻断。此结论只覆盖固定的 ROG 三项与 Pocket 五项元数据资格，实际执行仍须根代理的精确 GO。没有导入候选模块、执行案例、调用 Reader/native、打开正式特征或标签，也没有修改原资格、生产源码或 Git refs。

## 1. 原发现与最小修复

保留原 BLOCKER_V1.json，不追改旧 V3 的未执行状态。实际 ROG CPython 3.14 的 _bootstrap_external.py 为 57,685 B、SHA256 b9af1fb7b625030cf5ee06b39aeb7838c2a30c97ddee09410286b7afbd8b7098。其 SourceLoader 即使禁写字节码也先尝试读取缓存；只有 OSError 分支回退至源文件。原审计 hook 对缺失缓存读抛 ValueError，会抢先中止导入。

已完整读 R2 的 14,924 B metadata_runtime.py（ab489a441a6edb87f39c439fca93b989e7024b37dfd234b8793e83eb70e0435b），并用纯文本应用已冻结 1,758 B diff，所得文本与新源码完全相等。变化只有 importlib.util、由已准入 .py 计算 optimization='' 的精确缓存路径集合，以及位于通用 allowlist 之前的缓存处理。只读缓存尝试抛 FileNotFoundError；缓存写尝试抛 PermissionError。没有增加目录级读取白名单，没有读取不受约束的 pyc。__debug__/optimize 检查和 -B/PYTHONDONTWRITEBYTECODE 保持。

两主机的 identity_cases.py 均实际读回 8,422 B、8ec04a4b006a5726f7766eb3eb06d638c3f98a4d02daf2d15ad958a4f786bdd4；两个 entry 也分别匹配原 257 B/bf84b895… 与 261 B/d5c858b4…。递归比较两份 INPUTS，新旧只有 output_directory 和 runner_revision 不同，全部实际原件、案例与资源语义保持。

## 2. hook 安装前的导入

两个新运行器目录均已独立只读列名，包含预期冻结文件；又分别对明确的 __pycache__ 路径查询，均返回 Path not found。这是当前目录观测，不是对任意外部并发写入的安全证明。实际 entry 先取一次 monotonic_ns，再导入同目录 metadata_runtime；本次没有预存可执行缓存可在 hook 之前替代该模块。后续精确字节守卫仍须在运行中通过。

已沿实际运行分支核对导入图：
- profile：identity_cases → profile_artifacts → bindings、head_artifacts；head_artifacts 只再引用 bindings/pathlib。
- capacity：identity_cases → partial_projection、raw_projection → bindings、head_artifacts、storage_contract → capacity_admission。
- bindings 的模块级工作只有常量、tuple/range、两个 re.compile 与类/函数定义；其他候选模块只有常量、容器推导和函数定义。
- 本轮没有导入 ctypes、subprocess、socket、NumPy、SciPy、Autograd、native_science_child 或 reference_loader 的实际加载函数。不存在 ctypes.PyDLL(None)、CDLL/dlopen 或子进程派发的模块级路径。identity_cases 的 copy/pathlib 是标准库；其生产导入发生在 hook 之后。
- 即使读过 reference_loader.py，它的 load_references 未被本轮入口调用；不能把“已读源码”误写成执行了参考检查器或数值实现。

以上是具体冻结导入路径的静态结论，未以一个通用“无副作用”承诺替代逐模块核查。

## 3. 八项范围与真实拒绝位置

ROG 三项只创建一次实际原 curator/normalizer 元数据投影，并分别替换旧 A2 source pin、错误 adapter pin。正向核完整字段、同六编码、固定 seed 和原 72 小时 lease；负向要求精确 ValueError 且不形成 PROFILE.json。没有拟合、重建 head、生成数据或伪造 A2 PASS。

Pocket 五项读取既有六 CLI/十七 Reader 的容量资格、原 V9 父资格和根级 H/W/R/T/O 元数据。两项正向分别确认实际保留的 train16/owned1 partial 记录；完整 HAR 投影仍须在 actual scientific shared profile 门拒绝人工 profile。三个负例只改变 qualification/binary/source 的一个绑定参数，并在同一完整 capacity_config 绑定门拒绝。没有重新标记 artificial_qualification 为 har_science。

总数是八个案例、十二次顶层生产函数调用：五次 RETURN 与七次预期 ValueError。原有十七 Reader 是被读回的历史收件数，本轮新 Reader/native 均为零。原 30/133 父资格与新 6/17 容量资格仍分开，不合并成一项资格或重跑计数。

## 4. 资源、终态及原件边界

两 stage 各有一个固定首次 entry 时间、60 秒内部截止、90 秒 h 外层上限、512 MiB/单 CPU/nice15、8 MiB 新逻辑输出。累计内部预留为 120 秒，外层为 180 秒，不能称为一次 60 秒门。第二 stage 只有在根代理核实第一 stage 原 h 权威成功后才能派发；运行器自身没有跨主机读取第一 stage 来替代这一外部门。

每次生产调用先保存 CASE_INPUT/INPUT/BEGIN，再保存完整 RETURN 或 EXCEPTION。只有精确 ValueError 类型和指定消息才算预期否定例；ImportError、IO 拒绝或 incidental failure 不会被算成通过。88 个科学成员和 ROG 10/Pocket 54 个原元数据文件前后完整守卫；不读原人工 sparse padding，不执行或读二进制作为模型输入。

RESULT、TERMINAL、OBSERVED 必须全部 PASS，且不存在 AFTER_OBSERVED_DEADLINE_FAIL。最后测量回执写入并不自我计量，原 h succeeded/exit0、durable/complete、无取消、超时及重试仍为独立必要条件。没有把脚本返回或一个 PASS 字段替代整条终态。

本次附带核清 storage_contract_sha256=4d49… 指向协议 STORAGE_B2.json，而实际 Python storage_contract.py 为 113bfb97…；这两种身份语义不同，未擅改已冻结源。

## 5. 静态结论的边界

R2 闭合的是运行器源码导入障碍和八项元数据消费路径。它不能证明完整 HAR 执行成功、跨主机二进制动态资格、算法收益、连续两代改进或 RSI。正式 payload/模型权限没有由本报告增加。原 V3 阻断、R2 的未执行状态及所有精确文件身份分别保留。
