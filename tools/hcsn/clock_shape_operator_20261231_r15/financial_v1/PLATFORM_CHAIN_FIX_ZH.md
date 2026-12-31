# 金融R15科学前平台记录和正式接口修正

## 最小科学源变化

原 qualify.py 的 import platform 及 platform.platform() 被替换为 sys.platform 和 dict(zip(("sysname","nodename","release","version","machine"),os.uname()))。这是元数据记录变化，避免CPython Linux platform的processor查询启动未计入的uname helper。没有修改五矩、区间、目标、初值、求解次数、科学时钟或任何数学门。

原35223B驱动SHA1989317b551499e98c72866369a8b2e53cca0da6fb551f262d634f373c595bcb；新35303B驱动SHA51e7f3aea3d413c444a9a6d9b08147f39ffda635314d5e12a61d58a04702a663。六个数学库与四个普通输入的SHA逐项不变。wrapper只更新四个源/清单硬pin。builder除同一pin更新外，仅纠正产物清单元数据：用户14、系统自动2、Colab最终16；此区分同时进入执行清单。原单worker执行/回收逻辑不变。

## 原准备与失败完整保留

旧固定源5086fdb98890b46e3478f05c12779affde1a39c3的唯一普通builder已成功（H job1a2cdd20a10-13a23-5a1e，原材料总0.16170704399701208秒，builder返回stdout计0.07292696301010437秒）。旧payload164804B/SHAa43e3e49ba202c839ba422a6a62ac8a6233d3283730410db2a8fe0d0ef80607b保留，不能被新payload覆盖或混称同一次构建。

旧plan H job1a2cdd38a08-13a23-5a35以exit2返回PRIVATE_INPUT_ATTESTATION_NAME_RESERVED；从未调用execute，因此金融科学submit、worker、ODE均0。它源于CLI把保留的系统attestation错误列为用户artifact，不能记为云容量拒绝。当前正式实现还要求owning_task严格等于CLI request_id，修正后的入口使用源内原逻辑身份；旧失败计划身份独立保留。

## 静态核验与旧结果范围

唯一完整新链AST/hash调用：H job1a2cde1c34c-13a23-5adc，CPU0、128MiB AS、10/15秒CPU、20秒内部/25秒外部，实际0.08255026501137763秒。11源/清单、七科学源、完整十文件payload预览与全部新pins通过；0模型导入、0普通输入读取、0builder、0wrapper、0ODE。预览165215B/SHA667037cee9e5e561eb06cb78908949218510f4025ba350549435e37eddf89f79，后续必须与真实builder原件核对。

常漂移R15旧 qualify_clock_shape.py@37790bbac788bcc52818ddb2e709b445831faaac已全文只读核查，不含platform或subprocess导入/调用。该限定源检查不是历史全进程追踪，不重跑其既有成功科学，也不把本次金融修正写回旧执行身份。

本修订只解决科学前资源记账和正式接口接线。真正金融资格仍待一次固定执行；没有因为源码AST通过而宣称18字段或13科学门已通过。
