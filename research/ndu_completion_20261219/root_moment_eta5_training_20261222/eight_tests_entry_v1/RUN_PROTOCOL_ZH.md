# 固定八项 root moment 语义测试入口
状态：源码冻结，未运行任何测试、AST、import、模型训练或 H。Root 负责普通分支发表、物化和唯一实际派发。
## 文件与命令
唯一新运行 Python 是 run_tests.py，共 120 行。其余五个候选/父源与两个运行时 helper 全字节复用。
SOURCE_FREEZE 绑定十个 payload；连同 freeze 恰好 11 件、93237 B。
物化目标为 /home/qian-qi/.cache/ndu-root-moment-eta5-tests-282018167c22-v1/source_v1，只放 MATERIALIZATION_MAP 中的十一件，支持文稿不放入该目录。
固定输出是 /home/qian-qi/.cache/ndu-root-moment-eta5-tests-282018167c22-v1/run_v1，必须不存在；失败原件保留，不重用 key 自动重试。
执行器是 /home/qian-qi/.cache/ndu-e96-physical-runtime-recovery-282018167c22-v1/venv/bin/python；参数 -I -S -B、绝对入口、freeze SHA 见 REQUEST。
sys.path 显式限定冻结源、该物理 SITE 和三个标准库位置。候选 local 模块从已核 raw bytes 执行。
model/train/test/common/parent_model 原件不改；不调用 train.main、common.runtime 或训练优化循环。
## 运行时范围
RUNTIME.json 原始 9668 B、dde3f604… 来自已发表原物理 epoch；完整 pin 和正常分支路径见 SOURCE_BINDINGS。
EPOCH_BINDINGS 原文作为历史来源记录，不调用 epoch_facts，不重新读取其五份旧资格原件。
直接复用 recovered_runtime.Reader/bound_row：14 critical 首末两轮全 SHA、原 natural stat、显式链接链。
每遍返回 499303248 B；成功两遍 998606496 B。原 Reader 限 2GiB 预留、8192 read、1024 open、单次最多1MiB。
以上只是十四件子集；不表示重做 703 extras、installed 全树或全部 loaded runtime 的资格。
物理 executable/prefix/version、NumPy/Torch版本和 CPU build 必须与原 profile 对应。
线程固定2，interop固定1，deterministic开启；FE_TONEAREST 通过真实 libc fegetround 在导入前及测试前后核对。
七个 local 模块以及 NumPy/Torch入口路径受核；全部具有字符串 __file__ 的已加载模块路径首末记录。
## 八项测试与结果
原 unittest 模块、方法名和测试逻辑均不变；loader 的完整方法名单必须等于固定八名。
只创建这一组 suite 并运行一次，stderr 保留真实 unittest 文本；没有 mock、替代模型或自定义 passed oracle。
Result 构造时即保存真实对象，异常中断仍记 testsRun、started_tests、failure/error/skip/expectedFailure/unexpectedSuccess。
任何跳过、预期失败、意外成功、error、failure 或未满八项均不算通过。
完整320叶测试独立聚合返回的概率/奖励/费用；它不是对生成器、teacher 或物理 MAC 的第二实现。
两条梯度及固定成本的概率梯度由原手算例检查；batch 等式只涵盖同一参数点。
无 checkpoint/真实训练数据读取，优化更新数为0；不声称新训练收益、总体误差界或新端点验收。
## 时间、内存与失败
H 固定180s/2GiB/CPU200；源码150s工作、170s末门，均从初始 monotonic 起计。
SIGALRM 的 KeyboardInterrupt 子类使时间异常穿过 unittest 的普通测试异常处理；实际失败信息仍由外层保存。
C/native调用可能延迟 Python signal，H180 是该情形的硬终止；不把协作150s说成所有native操作的硬上限。
首错只保存一次；首末来源检查的异常进入 cleanup，不覆盖原首错。停止后的数值结果不能补记完成。
时间异常后仍尝试原有限收尾；每件最终 identity 前核170s。没有增加时间、安装或子进程。
SOURCE 前后完整读取各11件，共22次/186474返回字节；部分失败仅记录实际已返回读数。
## 输出与真实验收
RESULT strict JSON 不超过4MiB，原始序列化字节经整件读回。MANIFEST 只列 RESULT 的真实长度/SHA。
manifest 是固定一个成员、两个短字段的构造，最坏512B；输出目录必须恰有 RESULT/MANIFEST 两件。
全 stdout/stderr 与 H 的真实退出/EOF/持久终态由 Root 收取；本源码不伪填 H receipt。
打印后再核170s。即使 RESULT 曾写 passed，后续任一错误或 H 非零/未知都不能算整体完成。
源码首末同只证明这两次读取一致，不证明观察间所有系统状态连续不可变。
实际结果必须以后续两原件和 H 为准，SOURCE_MANIFEST/请求均不是运行通过的证明。
