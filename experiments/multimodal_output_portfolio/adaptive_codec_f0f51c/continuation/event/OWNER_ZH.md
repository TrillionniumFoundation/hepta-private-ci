# 在独立 HIA 实例中核对读出偏置

取 [hepta-private-ci 的原写回程序](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/702ac320c106ad03c19a03aef0370b80bd9ebb7d/research/wsp_continuation_20261225_3b67/native_bias3_patch_v1/BIAS3_PATCH.hia)与 [Hepta 编译器和本地执行服务](https://github.com/TrillionniumFoundation/Hepta/tree/efc25976cddc127aca6ec763aea404a723adc7e1)。源程序的四个双精度字在本任务中对应文字输出层的四项偏置。入口核对整行的前一版本，支持改动前 3 项，保留第 4 项。半径比较在存储字代表的精确实数上进行。

[编译过程](owner_patch.py)以服务的 HIA 汇编导入、Core 核验、原生生成、编码核验、执行和槽位采用依次进行。第一次在本地编译器依赖尚未全部固定时，服务报告实现身份变化，在源码导入前停止。所有依赖读取完毕后使用新的私有目录，安装清单在后续全流程一致。原 WSP 的编译器安装清单与本次不同，源字节、Core 和原生 ELF 的三个摘要均相同。

四个本地样例分别检验精确半径、半径缩小一个可表示数、第四个父字不符、逆向恢复。独立有理数计算确定完整 32 字节和状态。资格评估对同一构建作两次解释执行和两次原生执行，逐次核对状态和模型缓冲区。这个槽位采用仅说明程序能在研究实例使用，评价不含模型改进主张。

[调用过程](apply_owned.py)持久保存计划、调用键、服务绑定和输入摘要，再按精确代、工件申请租约。每次调用经服务原生子进程执行，确认终止后逐项取回五个缓冲区。验证读入的原字、候选、距离关系和真实文件摘要。安全释放并关闭所有权后，再以新进程原键请求确认过的结果，逐字比较服务回执和数据。未知结果不能直接重发或释放。这里的“恢复”指副本偏置字节恢复或已完成请求的持久重放，未模拟主机掉电时的文件系统原子提交，也没有动用产品槽位。

[控制实测](controls_v1.json)记录 4 个新调用、一次释放和 4 个跨进程回读。两次观察都只有 4 个已完成调用、0 个未决调用，且完整记录摘要相同。运行前将固定的 Hepta 目录加入 PYTHONPATH。下列 WORK 取新的本地私有目录，SOURCE 为上面的原始 HIA 文件。

~~~bash
python3 -B owner_patch.py "$SOURCE" "$WORK/service-test"
for mode in controls invoke replay
do
  python3 -B apply_owned.py "$WORK/service-test" "$WORK/checks.json" "$mode" || break
done
~~~
