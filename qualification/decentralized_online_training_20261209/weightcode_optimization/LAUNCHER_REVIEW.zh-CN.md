# 固定 SCAN 候选的独立重放启动器

源码已冻结在 `LAUNCHER_SOURCE_FREEZE.json`。当前只有源码解析、6 个零模型协议测试，以及对已完成原版 Update.record/deltas 的文件身份核验；没有执行候选，没有调用 SCAN forward 或 update，也没有读取新的 Hepta 80 题输出。`PROPOSED_CANDIDATE_COMMAND.json` 是待主审批准的实际主机命令，不是执行回执。

## 输入、方法和原版对应关系

`REPLAY_INPUT_PINS.json` 固定官方 commit `297c24db4b63c09a78d3552ac5f90865eaf95c9a` 的全部 558 个 Git 文件。549 个本地已物化文件另有 SHA256，其中包括全部 480 个 Python 源码；其余 9 个非代码文件固定 Git blob 身份。实际主机先核原 source-snapshot，再只把这些文件原样复制到新输出目录中的 verified_source。执行只从这份全新无 pycache 的源码树导入，结束后复查原树和执行副本。这样不依赖已有源码目录里的编译缓存或未跟踪文件。

HF 数据固定为原 revision `4c27541829737b8a4c438634d12792043409706d` 的 12 个已核文件及原 SHA256SUMS。父模型、经验、forward、model spec、task、private 和原 session/run.json 均在调用前后核验。启动器不会修改原记录来把候选伪装成作者原程序。

实际执行要求外部提供启动器 SHA 和真实原版 Update.record SHA。原版记录现已完成且摘要为 `137a8a4a1c848495cb61cd9e286a671a59ae45aa879e9cb38e06416f17e3f9de`；其原始 delta NPZ 摘要为 `8057047b4015f31fd76ebc03411d0e5f8e0bac37ed747bdfe63354329fc3c005`。只接受原程序成功、exit 0、300 秒预算、四线程、8 GiB、bubblewrap 的记录。候选实际 Sandbox.as_dict 必须与原记录完全相同，包括解释器路径和 program_driver SHA。

重放使用官方 `scan_experience`、`stage_student`、`stage_inputs`、`run_update`、`write_derived_patch`、`apply_patch` 和 `session_limits`。`scan_experience` 会重新执行父模型前向来验证经验，故它只在 `--execute` 分支中运行。默认预检只读文件，不导入 WeightCode/numpy，也不调用模型。

实际 candidate update 前，先用官方 stage_inputs 产生一套完整输入，逐项确认除程序文件外的所有字节摘要都等于真实原版 Update.record。实际 run_update 返回后，再确认它使用了同一套摘要。没有重抽经验、修改顺序或改变数学 helper。

## 结果与失败保留

启动器恰好调用一次候选 `run_update(..., wall_s=300.0)`。完整 Update.record、driver result、stdout/stderr 和原始 delta NPZ 保留。程序失败时正确保存 `ProgramProblem.run`；原官方 record-only wrapper 的失败分支字段问题不会在这里重复。

使用原始 delta 和官方 executor 先重建真实原版 child，无需任何 forward。然后将候选完整 child 保存为 `CANDIDATE_CHILD.npz`，并保存每个参数的 dtype、shape、值数量和 C-order 字节 SHA256。只有 canonical child 等于 `6c9bc3bdaf347dfb6c868a71f17506bea58ab51f82707f236692604dc34198a0`、实际变化数为 257，且所有 child tensor 与原 delta 重建结果逐字节相同，才通过等价检查。单独报告 delta NPZ 文件字节和 delta tensor 字节是否也相同，不用近似数值相等替代完整 child 身份。

原源码、执行副本、HF 输入、候选程序、原版记录/deltas 或启动器自身在结束时变化，都强制 `execution_complete=false`。原始输出仍保留。新输出目录 create-only；启动器不自动重试，不覆盖先前结果。

## 计时范围

两次 update_s 来自同一个固定 program_driver 在虚拟时钟安装前保存的真实 monotonic 函数。原版本次 update_s 为 128.0504143126309 秒。候选只比较该同口径 update_s，并另存完整 program process wall 与宿主各阶段时间。

原官方 CLI 包括测试集读取，候选没有重复读取。因此启动器不计算 CLI wall 加速比。候选 `scan_experience` 的经验验证时间单独保存，不藏进或移出 program update_s。一次前后比较只描述同主机本次观察；不做普遍统计加速结论。

启动器要求实际四核配额、8 GiB cgroup，并保存执行阶段 cpu.stat 差值。外层仍需按候选实际命令独立记录完整 wall、cpu.stat 和进程树状态，采用原 1,200 秒外层限制。rusage 的 child CPU 另存；原版已显示它不能代表本次全部 descendant CPU，不会把它当总 CPU 使用量。

这是诊断计算消除的公开固定实例重放。没有 BP 对照、没有新的 LLM 合成调用，也没有新的盲测样本；不会由候选更快推出普遍替代 BP。

## 零调用验证

`LAUNCHER_ZERO_CALL_TEST_LOG.txt`：6/6 通过。测试覆盖默认预检零 dispatch、模拟成功后 source 变化、原 delta 变化、主失败保留且不重试、dtype/有符号零不能冒充逐字节相同，以及只有程序文件可以不同而额外输入必须保留在比较内。模拟 dispatch 使用虚构 sentinel，不执行模型、candidate update 或 native。

主审对源码、最终 SHA 和物理命令批准后，才由实际主机的独立外壳执行一次候选。
