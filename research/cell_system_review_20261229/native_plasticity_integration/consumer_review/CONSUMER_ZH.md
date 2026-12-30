# Projected edit 原生候选消费者

`native_projected_edit.py` 提供 `NativeProjectedEdit.project()` 和 `project_many()`。它读取已保留、已验证的 HIA ELF，以四个 u64 参数调用 `cell_projected_edit_u32`，返回候选整数。Python 负责输入域、证据身份、加载和调用；投影计算没有 Python 数值 fallback。

此消费者没有 live Cell owner、参数存储、学习信号、发布接口或采用权，不表示 LEARN 或一般 RSI 已完成。

## 放置与使用

集成目标目录是 `tools/hcsn/native_plasticity_20261229/`。将本目录的两个 Python 文件和本说明放到该目录后，默认 evidence 路径从源文件位置定位到仓库内：

`research/cell_system_review_20261229/native_plasticity_integration`

当前 staging 执行必须显式传入该路径；本轮运行已经采用这一方式。默认路径的集成后验证由 root 另外记录。

```python
from tools.hcsn.native_plasticity_20261229.native_projected_edit import NativeProjectedEdit

with NativeProjectedEdit() as projector:
    value = projector.project(123, 1000, 17, 23)  # 117
    candidates = projector.project_many([
        (10, 10, 4294967295, 4294967295),
        (0, 100, 7, 2),
    ])  # (10, 5)
```

每个输入都必须是 Python exact `int`；bool、浮点值和 int 子类不属于公开入口接受的类型。令 `L=2^32-1`，有效域为 `0<=weight<=upper<=L`，正、负步长分别在 `[0,L]`。函数返回 `clip(weight+positive-negative,0,upper)`，正负步长先抵消再投影。

`project_many()` 只接受由四整数 list/tuple 行组成的 list/tuple。所有行先完成校验，然后校验证据，最后执行 FFI；结果是 tuple。空批次返回空 tuple，但仍检查消费者是否已关闭及证据身份。批量计算不会写任何 live 参数；若异常发生，公开入口不会返回部分候选元组。

## 实际绑定与生命周期

消费者固定 10 个文件的长度和 SHA256：Core、workload、object、最终 shared ELF、build receipt、独立 native evidence、两份保留的 verification 结果，以及 evaluation 结果和 receipt。构造时还核对四项已保留 proof outcome 的 subject、Core/ELF/build 身份和 evaluation 完整性；这些记录均不赋予 execution/adoption authority。

原 ELF 为 13,728 bytes，SHA256：

`6538729a9b496df07653e073ff16a0f86d7e2c6c5b576be528321457baf03cc6`

最终加载对象是私有临时目录中的字节快照。写入后再次校验内容，设为只读可执行，再使用立即绑定、局部符号可见性的 loader 模式加载；不重新打开原 ELF 路径作为执行对象。ABI 严格设为四个 `ctypes.c_uint64` 输入和一个 `ctypes.c_uint64` 输出。

每次公开单项调用或批次开始前都会重新检查保留文件的身份。文件变动时先关闭消费者，再抛出 `EvidenceMismatch`，不执行该次 FFI。批次内部只调用同一已加载快照，没有重新读取模型参数或 owner 状态。

`close()` 在锁内先拒绝后续 `project()`、`project_many()` 和重新进入上下文，清除函数引用，再恰一次释放保存的 `dlopen` 句柄，最终清理私有快照文件。`close()` 可重复调用。构造或 FFI 异常没有数值替代路径；若加载成功、但后续符号解析失败，同样释放句柄并清理快照。公开接口不支持外部保留或直接使用内部函数指针。

功能限于保留的 Linux x86-64 LP64 ELF。实际调用仍依赖原证明中的 Python/FFI、有效调用栈、loader、libc、硬件及无敌对 interposition 等假设；此消费者没有重跑或扩大原机器证明。

## 本轮真实回归

执行命令：

```sh
python -B /tmp/hepta_rsi_1596/projected_edit_consumer_staging/test_native_projected_edit.py \
  --evidence-dir /tmp/hepta_rsi_1596/repo/research/cell_system_review_20261229/native_plasticity_integration \
  --output /tmp/hepta_rsi_1596/projected_edit_consumer_staging/CONSUMER_TEST_RESULT.json
```

`CONSUMER_TEST_RESULT.json` 由上述实际测试进程生成，记录源码 SHA、10 个证据文件的 SHA、逐项结果和真实调用数。修后结果为 **12 tests、0 failures、0 errors、0 skipped，652 次完成的真实原生调用**：

| 内容 | 完成的真实原生调用 |
|---|---:|
| 冻结 workload 中全部合法记录 | 500 |
| 独立列出的边界与大幅抵消值 | 15 |
| 27 个抵消恒等式、54 对反射关系 | 135 |
| 关闭/清理与已检查快照加载检查 | 2 |
| 合计 | 652 |

冻结 workload 总共 512 条、506 组唯一参数。其中 12 条非法域记录在本消费者的 Python 公共入口拒绝，**没有在本轮消费者测试中执行非法 ABI 调用**。它们与 root 另行保留的原始 512-case HIA evaluation 的 native trap 结果属于不同证据。

负向回归还覆盖 44 个非法输入（含那 12 条记录）、6 个非法批次、10 个证据文件逐一等长字节变动、加载后的 ELF 源文件变动、关闭后拒绝、loader 失败清理，以及 FFI 异常时无 Python fallback。关闭和加载后符号失败的回归实际调用 `dlclose`，检查其恰一次执行，并在本轮 Linux `/proc/self/maps` 中观察原映射消失。故障注入使用的 mock 不记作真实 native 调用。

数值检查没有把作者 reference 函数作为唯一 oracle：测试不导入 `prepare.py`；除保留 fixture 外，还使用显式已知答案和 `project(w,u,k,k)=w`、`project(w,u,p,n)+project(u-w,u,n,p)=u` 两类关系。有限回归提供消费接线证据，不替代全域证明。

测试执行前后，root 原证据的所有被绑定文件保持相同字节。其他平台将明确跳过这些原生测试，不把 skip 标记成原生成功。这里没有 native speedup、净成本收益、live owner 更新或 RSI 完成声明。

## 独立审查与历史记录

首次 11-test 运行的源码、测试、说明和原始结果完整保存在 `history/initial/`。独立审阅发现初版只删除快照及拒绝 API，但 `ctypes.CDLL` 不会自动释放加载句柄，反复创建可能积累映射。修复增加了显式、恰一次 handle 释放以及加载后符号失败的回归；初次结果没有改写，修后 12-test 运行作为当前版本证据。两个版本均使用相同原始 HIA 证据，不把两次运行计作新的 HIA 证明或独立数值方法实验。
