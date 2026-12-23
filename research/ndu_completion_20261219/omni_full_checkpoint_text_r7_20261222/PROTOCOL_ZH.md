# Omni 完整 checkpoint 真实文本闭环：R7 V2

本轮保持固定 lijiang/Omni-Diffusion@2233ee1ae2aa2b63e00466197afdeea0ca9e0901 与 R1/R2 的科学目标、四请求、模型输入和计算预算。R7 V2修复R6对setuptools所属顶层METADATA/RECORD的选择规则，保留provider原有setuptools，任务不另装或抢占它。原Torch active要求setuptools>=77.0.3、完整官方whole-wheel/RECORD/native门仍强制；实际版本尚未知，不满足就早期拒绝。R6实际错误是one_distribution_metadata:setuptools，不能推断provider缺包或版本不符。不重发独立UNKNOWN元数据任务。
原 4 shard 合计 16,075,690,238 B、1,260 参数键；逐张量暂存安装仍不可使用，全部原 shard SHA 通过才 READY，之后才运行原生成器。不得整 shard 落盘、重试、分片规避上限或重复下载模型第二份。

## 同一进程的明确顺序

固定 CPython3.13.18、原 research-3600s-128m-v1、一个 T4，所有实际软/硬资源约束保留。启动器和 worker 各自新空 pycache；不得导入旧 pyc 或热替换 Torch。
原十个固定小wheel→setuptools既有模块路径的未验证观察及完整required-path metadata预检→完整官方 Torch wheel→只读原库/官方入口 overlay→所需native、声明包及实际provider setuptools的官方whole-wheel/完整RECORD→原required_imports、三个RapidFuzz有限CPU调用和实际模型/helper import→完整已加载闭包→四个有限ABI→闭包复核→meta→完整checkpoint→READY→四个真实请求。
ABI 单列 8,216 Linear MAC、其他操作/同步/IO/检查及真实 wall；它不是 Omni forward 或模型质量证据。模型构造前所有实际加载来源必须已核；模型阶段禁止新增分发下载，迟加载只允许已核同分发文件。
R7继承的 overlay/B 详细合同分别在 TORCH_OVERLAY_PROTOCOL_ZH.md、NATIVE_CLOSURE_PROTOCOL_ZH.md。OS/Python/driver 属显式 provider 信任边界，不宣称所有系统组件具有 PyPI 来源。
TensorInstaller.finish 之后再次 requires_grad_(False)、eval，并核所有参数。正常 frozen eval 才允许真实生成，训练更新仍为零。

## 既定输出与费用

四请求按原顺序 32/8/8/32 步，固定 seed、原 temperature0/entropy、32 新 token。相同原 generate、真实全 canvas、最多 80 backbone forward、逐 Linear shape/MAC；不把 token 变少等同于 backbone 成本减少。
保留 token、文本、未完成 MASK、原输出/失败与全部负成本比较；没有参考答案选择或质量调参。本轮只声称实际完成的文本闭环。真实图像/语音输出 codec、原生视频、四模态完成仍未建立。
CPU 当前 RSS、HWM/ru_maxrss 与 GPU peak 保留；原 CPU 8GiB / GPU reserved13GiB 门不变。初始化资格和模型推理的 peak 同属一个实际进程，不能删除前期峰值。

## 统一时钟与关闭

全部时间以官方 provider bootstrap 的同一 monotonic 起点计：小资产120s、launcher进入180s、private wheel安装360s、worker启动480s；来源核验/ABI/meta截止1200s、模型加载2880s、生成3400s、worker闭包复核3470s、owner实际等待3490s、外层身份3540s、归档3580s、官方总限3600s。
这些是阶段上限，不是额外顺延配额；最大网络/IO阻塞仍由同进程 alarm 和外层 Owner/官方监督收口。任何阶段失败立即保留原件，禁止自动重试、放宽阈值或改版本继续。
R1 的 posix_spawn 拒绝与 R2 的 RECORD 拒绝均保留；R2 实际一次 spawn 匹配/零 policy violation 只关闭相应接线。R3原failed/1与未确认release终态不改写；R4因原生版本误写精确门而failed/1、正常release0、实际nvjitlink版本未记录的原件不改；R5已实际failed/1（rapidfuzz缺失）并正常release/0，25项导入及native_preimport不能算ABI/model通过。R6的27例离线回归实际通过，provider却在元数据选择门failed/1并正常release/0；两项结论分开，模型请求/forward最终字段仍为null。R7只有真实OS/H退出、完整清单/流、Owner ECHILD、四shard/四请求和新来源/ABI门全通过才能声明成功；release单独核验。
当前为源码候选；具体冻结源码发布并核对后执行。所有关键状态留 ROG，root 唯一发布 Git。
