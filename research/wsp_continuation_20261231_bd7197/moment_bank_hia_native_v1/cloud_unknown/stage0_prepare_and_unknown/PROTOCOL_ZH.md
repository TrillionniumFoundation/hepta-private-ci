# Q29 原包的正常 Colab 元数据核验 v1

本次唯一 request 为 wsp-bd719729-q29-meta-colab-qiqian-v1。通过 ROG 的正式 /home/qian-qi/.local/bin/hepta-compute，指定 provider=colab、account=qiqian、accelerator=cpu，使用 public-ml-600s-work1g-art32m-v1；预期合同 SHA 为 ae67f2071ef73784efbfd9ffdff3e5a8c36cdbcda4095247412ae3c14525d1cc。plan 成功并核对目标、合同与来源后才 execute；正常 collect 回收两个声明产物，并释放本请求拥有的 runtime。不得改正式 profile、源大小限制或守卫；不得账户轮换、失败自动重试或重复发起未知任务。

原始准备 ZIP 为 1,046,195B，SHA 689390ff3cf69f312368c6fce851d785761357f53b46cb799ca305f8a592a927。其 69 个原字成员总计 5,708,074B，其中 SOURCE_FREEZE.json 为 12,211B，SHA fcf1907150e3b555ff4b1571fdf3b47d721cf917d5af8d645a3602fd952ccbab，绑定另外 68 文件。原 ZIP 作为 base64 内嵌到小于 2MiB 的正式源码中，不重构 ZIP、冻结或原始权重。

Cloud 任务只核对 ZIP 字节、精确成员闭包、CRC、全部冻结 SHA，安全排除绝对路径、穿越、重复、非普通文件和异常尺寸后，写到独占目录。只对 .py 使用 compile(..., 'exec') 生成未执行 code object，不 import 原 worker，不调用原 prepare/generator，不加载目标 ELF，不调用 native 函数，不重新读出权重。编译前后全部冻结字节再次核对，actual_once 必须不存在。原 .bin 仅为完整性哈希而读取，不做数值解码或 dot。

元数据报告保存实际完整 sys.version、解释器路径、Linux uname、机器 x86_64、little-endian、64 位 sys.maxsize，以及语法检查路径。平台不匹配直接失败。Python 审计钩子拒绝 ctypes.dlopen、进程启动、科学库导入和执行解包目录中的 code object；它是 Python 事件守卫，不是操作系统级沙箱声明。

声明产物仅 MOMENT_BANK_Q29_PREPARATION_EVIDENCE.zip 与 CLOUD_METADATA.json。后者绑定原 archive/freeze，并保持 scientific_execution_admitted=false。只能由真实 provider/collector 的最终状态和 exit 支持本次元数据成功；报告的 proposed_process_exit_code 单独不够。

ROG 暂存时可将最终源码分两段，各段小于 H stdin 的 1MiB 上限。每段单独 create-only/fsync/读回，最后按固定顺序重组，核完整源码 SHA 与长度，再交正式 plan。该分段只运输字节，不执行片段，不改变正式源码或 profile。元数据请求 --timeout 60，不包含任何新的神经/参考计算。未来四个原生科学调用仍由 root 独占派发，并另需独立源审、实际环境绑定与新执行准入；本元数据成功不替代它们。
