# Barycentric 独立执行包装：已准备，尚未派发

## 1. 固定身份和当前状态

科学源码固定于 c55e33d0433666cfbec1573bfe14aba8e971b7a1，原协议仍为 42/78 状态、12 例、36 个检查点、最多 39 次顶层累计真值请求、仅 split gate。包装不改变科学源码或验收门。

拟用 request ID：

    hcsn-state-barycentric-c55e33-20261230-v1

当前只用标准库完成来源字节/SHA 核对、AST 解析与 payload 生成。没有导入科学模块，没有点探测、plan、execute、账号选择或资源预留。tomas 槽位不由本包装选择；账号由根控制器在源码及包装独审放行后统一安排。

[cloud_payload.STATIC.json](cloud_payload.STATIC.json) 保存实际准备记录：15 个固定源文件共 141676 字节；生成 payload 为 175205 字节，小于本地 256 KiB 预检查上限。payload SHA256：

    2f1cd4f268eb1589390a04a34ad98dd224c7418e557939947065c28bcfbe733e

本地尺寸预检查不等于供应者已经准入。完整云请求仍以实际 plan 返回为准。

## 2. 文件职责

- [build_payload.py](build_payload.py)：只读 15 个固定源与两个包装组件，逐字节验证 SHA，生成可提交源及静态收据；不调用任何供应者或科学程序。
- [child.py](child.py)：实际运行时，在 NumPy 导入前设置资源限制，核对舍入/库版本，再进入已冻结的科学入口。
- [controller.py](controller.py)：监督唯一子进程、记录实际状态、终止和回收进程组、收集已存在结果并归档。
- [cloud_payload.py](cloud_payload.py)：已生成的完整明文源包。固定来源保留为 UTF-8 文本；Gaussian 表中的大整数不经过 JavaScript Number 重建。
- [cloud_payload.STATIC.json](cloud_payload.STATIC.json)：上述生成步骤的实际记录；不是科学执行收据。

从包含固定文件的目录重新生成时，输出必须是新的空路径。builder 会拒绝来源或组件 SHA 不匹配，不读取 main 的变化来自动更新科学身份。这里只给复现命令，没有执行科学工作：

    python execution/build_payload.py --source-root <fixed-source-root> --output <new-payload-path>

## 3. 真正生效的资源和数值环境

实际子进程启动后、NumPy 导入前：

1. 在 Linux 的实际允许 affinity 中选一个 CPU，并读取设置后的集合。
2. 设置 RLIMIT_AS 软/硬限均为 1073741824 字节。
3. 将四个常用数值线程环境变量设为 1；不把该声明当作 affinity 的替代品。
4. 读取 glibc libm 的 fegetround，要求实际为 FE_TONEAREST=0；只检查，不修改舍入模式。另核对 binary64 的 radix、mantissa 与 exponent 参数。
5. 读取已安装 mpmath 版本，要求 1.3.0。科学程序结束时再记录实际导入版本、mp.dps=90、iv.dps=80、舍入模式和实际资源限制。

不满足上述合同直接失败；包装不安装、降级或替换依赖。运行后检查同样是环境/身份检查，不产生新的 Gaussian、首达、ODE 或金融求值。

父进程只启动一次科学子进程，使用独立进程会话；240 秒超时时发 SIGKILL 到该进程组并回收。父进程异常时也清理同一个子进程，绝不启动替代子进程。科学 180 秒预算继续由原 Budget 执行；600 秒供应者 profile 容量不能替代科学预算。准备、导入、内部归档、监督等待和外部归档的成本分别记录。

## 4. 失败保存的准确范围

现有冻结科学源码先将 row、curvature、请求事件和数组挂载在 RAM，仅在阶段边界写 PROGRESS。包装不会改写源码或猴子补丁强制增加落盘，因此：

- 正常 Python 预算/算术异常可进入原程序 finally，保存已有数组、精确历史、请求状态和失败上下文。
- OS 强杀、内存限制终止或介质失效不能保证执行 finally。包装只能收集已经存在的阶段 PROGRESS、stdout/stderr、资源记录和其他实际文件。
- 最近未落盘的数组、事件和完整调用数必须标为未知或已有记录的下界，不能声称已经保存。
- 未确认终止的子进程不能判为接受；控制器还要对原 job 做正常的终止/释放确认。

包装优先验证内部 ZIP 是否与子进程最终收据的 SHA/长度一致。验证通过才作为完整内部档案打包；否则打包现存原始文件，未验证/部分写入的 ZIP 留在原 provider 路径并记录其身份，不拿它替代原始证据。不会删除原始失败材料。

重复运行会拒绝已有 run 目录或已有最终产物，不覆盖旧执行，也不因此重新实验。输出丢失只恢复同一个 request，不以新 request 补跑。

## 5. 接受条件彼此分开

外部收据必须同时核对：

- 实际子进程启动且正常终止，没有触发硬超时；
- 来源字节与固定 manifest 一致；
- 资源、舍入模式和实际 mpmath 合同成立；
- 科学 JSON 和最终科学收据的 source commit、execution ID 相同；
- 仍是 6 模型、12 例、36 点、39 次顶层真值、split-only；
- 科学 acceptance 和最终科学收据 acceptance 都为 true；
- 内部归档与收据一致，外部 ZIP 成功且不超过该 profile 的 32 MiB 产物上限。

exit 0、REMOTE_TERMINAL、一个成功的进程包装或一次成功下载，都不能单独替代这些门。科学成功但交付/资源收据失败须分别保留状态，不能合并写成全通过。

## 6. 根控制器的正常资源生命周期

本 payload 不持有控制面凭证，也不能自行释放供应者账号。后续根控制器按原 request 完成以下操作，不建立定时任务：

| 阶段 | 可确认的事实 | 后续动作 |
|---|---|---|
| prepared_not_dispatched | 仅有已验证明文源包 | 源码/包装独审后再选实际可用账号 |
| plan accepted | 该请求通过实际资源/来源准入 | 在同一 request 下 execute |
| execute requested | 控制面已请求执行 | 读取真实 provider/adapter 状态，不能仅凭工具进程 job ID 称科学已启动 |
| remote terminal | 原远端任务已终止 | collect 原请求的两个声明产物和原日志 |
| collected | 已取得实际产物 | 校验 SHA、科学门、最终收据和全部成本 |
| release confirmed | 原账号/任务资源已确认释放 | 记录确认；失败也不能跳过释放 |

ACCOUNT_OR_REQUEST_BUSY、容量冲突、PLANNED 或 launch_unknown 不等于完成科学执行。未知时只 inspect/recover 原请求；不悄悄更换账户重复同一面板。若实际终止无法确认，保留未知并由控制面处理原 job，不由 payload 自称已经释放。

拟声明产物为：

    BARYCENTRIC_CLOUD_RESULTS.zip
    BARYCENTRIC_CLOUD_RECEIPT.json

实际 Colab 派发可使用已批准的 public-ml-600s-work1g-art32m-v1 CPU profile；此处没有发出该调用。若另获指示使用其他主机，必须显式设置真实 HCSN_EXECUTION_PROVIDER，并保留供应者的实际派发/收集证据，不能沿用错误环境标签。

## 7. 仍然开放

包装已经生成并通过静态语法与身份核验；科学任务尚未运行，供应者尚未选择。新 split bound 是否达到原门、实际时间/内存/产物体积是否在预算内，全部留给获准后的唯一执行。失败须发布真实失败证据，不能用旧 total nodal defect 结果替代。
