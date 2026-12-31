# Retained storage V2：唯一资格运输协议

状态：SOURCE_ONLY。这里只准备原 210 例的独立启动器，尚未执行资格；最终命令和 RUN 须经 ROOT 末审。本运输不改 46 件 V2/历史源、91 份原依据、210/44 计数、阈值或原 Copy15。

## 执行与资源

固定旧 venv 的 Python3.12.3 / Torch2.9.1+cpu / CUDA null。现成正式 Colab 原观察为 Python3.13.18，已构成此次严格版本不匹配；沿 ROOT 具体授权走 ROG，不再空探测，不修改 provider 配置或旧 UNKNOWN 请求。

H 外任务 180 秒、CPU100%、MemoryMax2GiB、nice10。120 秒科学树由逐字保留的 subreaper 监督；原入口内部90秒保持。driver 与科学子进程均为独立进程，AS16GiB/FSIZE4MiB、单CPU affinity。driver 和原入口分别读回自身 cgroup memory.max、cpu.max、PID membership；只有实际值正确才继续。H 请求本身不作为证明。

科学子进程只先核 Python/Torch/CUDA，再把新 namespace 父目录加入 sys.path，以 runpy 调用原 qualify_storage。Torch线程设置仍由原 torch_cases 执行一次，避免重复设置 interop。环境导入及来源检查计入外部科学树和实际host时间，原90秒入口计时范围不改。

## 停止与失败

driver 在启动唯一helper之前成为独立subreaper；helper本身也沿原协议成为subreaper。原helper限120秒并负责后代回收。driver等待上限135秒，异常时再对其已收养的自有后代执行5秒有界清理。日志从调用前直接打开写文件，timeout不会丢失已写流。

只有driver真实ECHILD清理完成后才读取/hash科学结果或private fixtures。缺helper回执、非零退出、任何源变化或收取问题均使最终passed为false。launch attempt后scientific_started为null，只有原receipt中的leaderPID才确认true；不把unknown写false。没有自动科学重跑。

原异常、PARTIAL、QUALIFICATION、两套stdout/stderr及所有fixture均保留。Child的二次保存错误另列并保原主异常。科学210/44门、helper成功门、source前后相等、完整停止及容量门分别记录。

## 原件和公开边界

无媒体、旧Tensor、权重或native ELF数据输入；91份basis是明确源码依赖。private_fixtures下新SQLite与sidecars全部私有，仅读字节哈希，不加载或恢复旧实验数据库。

公开白名单只含QUALIFICATION/PARTIAL、指定源码/资源/监督/失败JSON与四个执行日志。未知临时文件保留且默认私有。每个JSON不超过2MiB，每文件不超过4MiB。RUN_RECEIPT自身长度通过固定点计入目录总量，保留目录加128KiB外层流预留必须不超过32MiB。收取时还需核真实H stdout/stderr合计在预留内，才能闭合inclusive容量；未观察外层流前不声称该最终核对已完成。

本任务实际Torch buffer/clone/finite/hash与三个原方法来源正例、八个来源拒绝均计host时间，但不实例化decoder、不调用模型forward/backward、native或NDU根。成功也不等于producer重新执行、pruned selector或完整setup收益已通过。

## 冻结与准入

BUILD_TRANSPORT只逐字读/复制源码、AST解析和生成RUN/候选/精确H invocation，不导入Torch或资格模块。actual目录必须不存在。实际运行前后逐件核全部原源、依据和运输身份；原source gate与版本不匹配证据在RUN中绑定。唯一科学key冻结后不因失败改key或补试。
