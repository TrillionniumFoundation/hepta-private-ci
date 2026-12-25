# R7 V2 完整 checkpoint 尝试：实际失败，资源已释放

固定发布 44204128046093579d807f25f9e99a7b19596fc2，冻结 d69c7a76b2b2f90412b526f0303f0337cadd5eda9480f54f1868c3f35612542a。唯一 provider 任务失败/exit 1；监督控制命令 exit 0 只证明回执已取得。云端确认进程组停止，正常 release 实际 exit 0、phase=released、仅一次释放提交。旧 UNKNOWN 元数据任务没有重交。

本次保留 provider 原 setuptools，实际观察为 **84.2.1**。其对应官方 whole wheel 与外层完整 RECORD 校验通过；原选定依赖计划 **88 个分发、1269 条要求**通过。原有限回归的 77.0.3 仅是 fixture，不冒充 provider 实际版本。21 科学源与 30 旧输入首末一致。

执行已到 official_native_preimport_closed、36 条 required-import 成功事件和 3 次 RapidFuzz 本机探针，随后在 LoadedClosure.observe("imports") 的 **sys.modules 文件循环**失败：unowned_loaded_file_outside_declared_system_roots。此时尚未到该函数的 native maps 循环，也未进入后继完整 native ABI、meta、checkpoint commit 或 text 阶段。3 次字符串距离探针不计作模型前向。

**具体被拒 module/path 未记录。** 原观察器只在整轮验证成功后写完整模块快照，失败时保留的是错误码、调用栈与部分计数；49 个 required-module 身份不能替代全部模块清单。运行时生成临时 Python 源只是待查假设，不作为本次实测归因，也不据此放行 /tmp 或其它目录。

原公开摘要中的请求数/骨干前向数均为 null，原样保留；worker 中 pre-ready 两计数为 0，属于不同记录范围。没有 load commit、text 结果或完整 ABI 结果。可见 T4/CUDA 信息、依赖源验证及局部探针均不构成完整模型或四模态成功。FunASR 的非选定全包健康仍未声明；stdout 的可选 torch_complex 提示不是本次首错。

原完整归档 **183 成员、展开 23,344,318 B、压缩 3,282,440 B**，SHA256 100d76d761b516df0f2c3182f1e1be95b5d556768ebf5b6d82658471d51a265c。外层 182 个 manifest payload 与科学层 119 个 payload 的集合及全部字节已保存后核对；私有完整工具收据另存。公共清单保留相对原路径，账户、nonce 与工具能力不进入本投影。

本投影仅解析保存 JSON/日志并复制三份原清单和原摘要；未重跑回归、导入依赖、调用 native/模型或分配 GPU。监督区间与 worker 区间分别记录，均不是推理性能。
