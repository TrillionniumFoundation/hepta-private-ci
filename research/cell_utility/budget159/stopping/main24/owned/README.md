# 用 HIA 本机服务写入 M24 并复验实际返回的动作

**两次独立往返都恢复了原始四个二进制字和全部 12,974 个原始可达状态的动作。** 仅登记临时服务中的原生核。模型副本没有上线。已知[候选的独立评分](../README.md)未通过，写回成功不改变效用判定。

[预案](PLAN.md) · [客户端](run.py) · [结果](results.json) · [测试](test_results.py) · [初次计时](time.json) · [复跑计时](time_repeat.json)

## 证据链

1. 在新目录启动源码原样的 HIAAgentService 和经目录校验的 ToolClient。绑定工作进程、后端和调用目录。以 M24 的实际输入冻结单个测试，在 Core 验证后编译，重建编码并核对 38,520 字节 ELF。基准与候选为同一程序，两个虚拟机各执行 167,076 步。两个原生和两个虚拟机观察都核对了状态及五个缓冲区的摘要。
2. 在空槽登记第 1 代，仅租用该产物。每次检查返回状态、确认终止、所有缓冲区内容与来源，以及服务端已提交的原始请求和结果。反向调用读取前向返回的实际模型。关闭后重新检查十份缓冲区和服务记录，未关闭租约和待处理调用均为零。
3. 把每个方向返回的模型字节分别放入独立 E6 副本并序列化，经上游 Actor 重载，重算已冻结的 2,048 个模拟任务。写入后有 7,752 个可达状态，702 个任务动作树改变。两个方向的全部树与已知参照相同。两次去掉计时的结果文件逐字相同。

| 同机墙钟秒 | 首轮 | 复跑 |
| --- | ---: | ---: |
| 初始化、编译、执行资格、登记 | 9.462 | 10.496 |
| 租用、两次调用、核验和关闭 | 1.433 | 0.740 |
| 其中前向调用 | 0.922 | 0.302 |
| 其中反向调用 | 0.371 | 0.283 |
| 训练对照重建与动作复算 | 29.726 | 34.108 |

两个样本均与其他研究并行。计时从解析输入后开始。没有相同服务边界的 BP 基准。仅在本机验证受控写入与还原，未重建 M23 原始云端运行包，未建立跨节点原子提交或消费证明。

第一次只运行到空槽登记。随后首个往返试跑在前向成功后读取纳秒字段时中断，服务存储的是十进制字符串。核对该行已完成、无待定后，用原绑定及已登记请求调用 close_existing，确认已关闭且活跃租约为零。没有重发。修改为先验证规范十进制格式，再转整数比较。上表两次均从空目录开始。

## 复算

在本研究根目录沿用[五个 E6 输入](../../README.md)。M22 取自[原生核说明](../../guard/README.md)所列目录。HTMP 为 [Hepta 工具源码](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/e8e4620c38ddad64a57a8fc54aed027fb85b82b7)的检出根。需要该版本的依赖、本机编译器、链接器和原生进程执行条件。工具日志只存本地。

~~~sh
export M22 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
export PYTHONPATH="$HTMP:$PWD"
for trial in one two; do
  python -B -m budget159.stopping.main24.owned.run "$V147" "$E6_SRC" "$V2_PATH" "$R4" "$E6_CHECKPOINT" "$out/$trial"
  cmp "$out/$trial/results.json" budget159/stopping/main24/owned/results.json
done
python -B -m unittest budget159.stopping.main24.owned.test_results
~~~
