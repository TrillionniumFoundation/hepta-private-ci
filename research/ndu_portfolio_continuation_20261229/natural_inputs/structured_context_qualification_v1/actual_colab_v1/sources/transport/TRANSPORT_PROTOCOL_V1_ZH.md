# E_t+C 固定资格运输 V1

本文件是源码准备合同，尚未执行新模型资格。23 个科学文件保持 cd283aaa… 原字节；8 个原始输入合计 1,473,682 B，复用已准备的 batch4，科学入口只取每模态固定第一个训练样本。源、检查点、方向、步长与门限不变。

## 环境与单次入口

优先普通 Colab private CPU600，冻结 Python 3.13.18、Torch 2.14.1+cpu、CUDA None，以及既有迁移实际的 git/config 摘要。迁移只支持原图像/语音 FP64 范围；本次新增 E_t+C 仍待资格验证。不复用未知 Metric lease，不把能力匹配称为当前 ready 或已经分配。

public entry 只展开公共模块并启动独立 OS driver。只有 driver 和 child 设置一 CPU affinity、AS16GiB；须读回正式 FSIZE4MiB。原内部界限180s，独立 subreaper 整树240s，provider600s。总树内存帽未建立，cgroup 仅记录实际可读观察，不写 H 请求或把 AS 当作 aggregate。

唯一科学入口为冻结 qualify_structured.py。固定两模态、24 streams、4 autograd、16 FD endpoints、53479936 dense MAC、2208 block events、4948480 逻辑输出字节；0训练、0scalar root、0native。弱信号仍完成原固定工作，scientific=false 与运输完整性分开。

## 清理与失败

复用已实测的600s上限 subreaper 原字节，但本次 deadline 只给240s。它收养跨 session 后代，以 waitpid ECHILD 证明回收后才读结果、hash日志和归档。父 driver 的日志在启动前即独占打开并直接写盘，timeout 不会丢捕获流。无清静回执只写安全故障记录，不读取仍可能变化的产物。未知启动不能推断为零工作。

完整、弱信号或异常都保留源/输入before-after、公开JSON/JSONL、16声明PT及部分/未列文件。未知路径一律私有。不反序列化Tensor、不补跑、不提高限制。实际费用、功能恒等、信号/FD、固定计数和归档门分别呈现。

## FSIZE与分卷

沿用逐字 volume_stream.py dbc93beb…及已经通过的4项标准库夹具，不重复夹具。固定4公共卷、24私有卷、1manifest，共29用户文件；平台另2件，总31。training_public/training_private 名称只是原编码格式，不表示训练。

每卷payload≤4MiB−4096且ZIP容器≤4MiB，不生成完整大ZIP临时文件。无数据卷为22B合法空ZIP。先为manifest预留4MiB、每卷预留4096B；用户≤88MiB，加平台最大8MiB后≤96MiB。manifest自身固定点计入实际容量；collect后仍核平台两件真实大小。

科学原PT writer在创建前估算、每次write按memoryview.nbytes限制单件4MiB和合计48MiB。公共JSON写前≤4MiB。generic hook门原为8MiB，但冻结调用图最多13146行，独立源码审确认每行≤207B；沿256B保守帽得3365376B。此界仅适用本固定ASCII路径，不能推广任意调用者。PARTIAL最多256项固定小记录；其他文件仍独立量测。

RECOVER_VOLUMES用单个bounded fragment的逻辑ZIP随机访问视图检查完整身份、成员CRC/SHA；只有指定新目录才逐成员恢复，绝不生成大ZIP或加载Tensor。任何FSIZE/容量/数量错误均保留原件与已写分卷，报告失败，不分第二job。公共卷容量在压缩后实测，不预称交付成功。

## 范围

仅固定独立训练样本的E_t+C前向恒等、总梯度与有界生命周期。无跨模态共同语义、质量提升、学习初态、生产owner fencing或新进程恢复主张。既有弱信号、负质量及未知云任务状态保持。
