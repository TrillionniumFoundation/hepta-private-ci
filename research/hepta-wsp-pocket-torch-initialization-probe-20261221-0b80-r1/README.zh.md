# Pocket4 Torch 初始化元数据探针：设备打开路径

## 结论与边界

固定 15 步的独立单次探针完成，0 checkpoint 读取、0 Tensor forward、0 尾部、0 encoder、0 DP、0 拟合。第 13 步 `torch.__config__.show()` 之前，记录中的 GPU 描述符列表为空；该步之后首次出现 `/dev/kfd` 与 `/dev/dri/renderD128`。完整描述符列表还记录了 `/dev/accel/accel0`。同时，`torch.cuda.is_initialized()` 在 Torch 导入之后的所有快照中一直为 false。

这说明该环境中“cuda.is_initialized 为 false”不足以证明进程没有打开设备。结果是这一个新进程、固定调用序列的 before/after 观察；没有扩展 API、枚举设备、分配 GPU Tensor、重复探针或测量 GPU 工作量。源中的 GPU_allocation_requests=0 只计显式请求，不能推出零隐式 GPU 活动、零设备影响或一般 CPU 隔离资格。

原 552 尾部事件仍为 FAILED，其 CPU_ONLY_BOUNDARY 和完整 NOOP 失败不改状态、不调阈值，也没有重跑 1104 次尾部。

## 原字观察

| 时点 | cuda.is_initialized | GPU 子列表 | 完整 fd 的额外设备 |
|---|---|---|---|
| Torch 导入之后至第 12 步 NumPy 配置查询之后 | false | 空 | 无上述三设备 |
| 第 13 步 Torch 配置查询之后 | false | /dev/kfd：fd4、major508/minor0；/dev/dri/renderD128：fd8、major226/minor128 | /dev/accel/accel0：fd5、major261/minor0 |
| 第 14、15 步及最终快照 | false | 保持上述记录 | 保持上述记录 |

原协议 GPU 子列表只筛选 /dev/kfd 和 /dev/dri；/dev/accel 来自已冻结的完整 fd 记录，没有事后扩大探针 API。每步 before/after 都保存完整 fd、设备 major/minor、映射的 GPU 库路径与 CPU affinity。

stderr 为 110 B 的 rocSHMEM / libnuma 提示，与原 552 日志原字相同（SHA750c6c0facb6027d81ae964415a98f8fa181fed4ef4821b164bb0aa0c9404b48）。提示与描述符变化同时出现于该执行记录中；仅凭文本不能确定内部驱动调用链。

## 与原 552 源码的关系

对原 source SHA c9fb10f9a342a180db7eec44ed33903fcda10dc9fbc47aec2cfa1b1c4727c395 静态核验：`torch.__config__.show()` 位于第 155 行 NUMERIC_PROFILE_BEFORE_ROWS 构造，**在全部尾部循环之前**。原首个 CPU 边界更早，最终边界在 1104 次尾部后失败；边界函数在抛出前没有保存两个子条件值。

新探针给出一个与原调用顺序相容的设备打开路径，但不能证明原进程在第 155 行的实际 fd 状态、不能把最终失败归到已确定的子条件，也不能声称设备状态直到 forward 才变化。STATIC_SOURCE_ORDER.json 保留相应原字片段与完整源 hash。

## 冻结与成本

- 正式 job：1a29a3a3602-d253-5980；独立 stable key：wsp0b80-pocket-torch-initialization-metadata-actual-v1；exit0，15/15 步。
- source：6434 B，SHA4c6f6c789f802df34aa3f1d0e32df025c678a7ecf23de8f4815540d50f661dc8。
- 最终 protocol：2601 B，SHAf064af6ea1b463df0be25f322369782119fafe98c155b5495447002502b0c236；仅将已审 DRAFT 的 status 改为 FROZEN_APPROVED_ONCE。
- 原有 Pocket4 Python3.14.4 / Torch2.13.0+rocm7.14.0 / NumPy2.4.1 venv；既有屏蔽环境、单 CPU、nice15、2 GiB、60 秒 worker 上限。
- CPU 1.8537687790000001 秒；wall 2.8670564289204776 秒；峰值 RSS 928476 KiB。
- 源码 staging job1a29a3a1a70-d253-597b 只写入并校验独立目录，未 import Torch。
- METADATA_PROBE_COMPLETE 仅说明固定诊断序列完成，不是 CPU-only gate 通过。

后续只进行单独冻结的原 capture H 的 W3 pairwise 保护空间 0-fit 上界诊断；不新增 probe API、不读取生产大模型、不改变原样本或失败记录。
