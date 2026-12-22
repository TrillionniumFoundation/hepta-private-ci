# Native226 V2：实际 CLI 依赖资格修正

## V1 原始事件，不回写

ROG job 1a29df5416b-d253-aa5f 实际 exit 1，phase=preflight，native_started=false，native_exit=null。因此已知原生前向为 0、没有 CE、没有96次前向进展。原始 LAUNCH_RESULT 的 native_forward_calls 字段因没有完整原生回执而为 null；这里的0来自更早的实际 child 未启动状态，不篡改原字段。

实际 parent user CPU 0.024073 秒、system CPU 0.007103 秒，合计0.031179秒；wall0.03190925996750593秒。源前后61个被冻结文件一致。原execution-v1、原完整freeze e77160a41a1d01b05065f110006377e7ff9129adb4e13d786762f60ff5b1de58及全部权威H日志保留。

拒绝项是实际CLI初始化新增的五个native映射：Python _bz2、_lzma、_zstd，以及系统libbz2/liblzma。V1 metadata只导入launcher并定义main，没有构造ArgumentParser，因此它通过了不完整的metadata覆盖，而真实main按严格映射检查拒绝。此问题是执行准备覆盖缺口，不是模型数值失败。

## 最小改动

run_once_v2.py 从原源码提取唯一 parse_cli(argv=None) helper，原main直接调用它。metadata probe调用同一个函数，经过实际 ArgumentParser构造、两个选项注册、parse_args解析。没有单独仿造解析器。runtime/FULL_CLI_METADATA_QUALIFICATION.json保存新增mapping、全部新module名字及实际argparse/shutil源窗口，用于独立复核加载链。

V2 runtime文件保存当时实际52个原外部依赖及新增依赖的完整路径、大小和SHA；运行仍要求当前native mappings全部属于精确冻结集合，未变成宽泛allowlist、未忽略压缩库、未关闭匹配。旧runtime pin仍原字保留。所有新项仅是CLI控制程序的真实依赖，模型二进制、原生数学库和参数没有变化。

其他launcher差异仅为：明确attempt_id，schema版本、runtime V2文件名、create-only execution-v2目录，并在最终结果单列V1成本。完整LAUNCHER_V1_TO_V2.patch随包保存。check_outputs_v1.py完全不变。

## 输入、模型与科学预算不变

源码候选29个文件保持 source freeze 408cb325f0b700e5ce2d03ae80adb2f9a5c7705baa2e5115ee0f513026123019。没有重新编译；原ELF仍为71f50d7425c4f0d0ed8b9458acc12b5238d5b0ff1e58d27e097047e0f08f9352。固定四面3/3/2/3、32样本、同166/226比较和全部原预算不变。

新尝试身份为 p15-native226-runtime-qualified-attempt2-d01ae8c518bc-v2；原生科学身份仍为 p15-native226-fixed-sse-round0-d01ae8c518bc-v1。这是首个实际模型事件的第二次准入准备，不是另一个统计样本或新的候选。

H外层1CPU/512MiB/115秒；内部60CPU/90wall/512MiB、总输出32MiB/单文件4MiB，全部保留。仍先全32基线/零扩展资格，再固定32编辑；负CE分类不会触发重试。

本包只完成V2 metadata准备。execution-v2必须不存在；root复核新pins、diff和metadata结果后才能确认新尝试。不得删除或覆写已失败的V1目录，不得直接拿V1freeze重新启动。

## 成本与解释

compile-only原一次CPU1.168300秒、wall1.4750311591196805秒及全部警告另计，编译二进制没有再构建。V1准入CPU0.031179秒/wall0.03190925996750593秒不隐藏。V2若获准执行，必须独立记录其CPU/wall、原生attempt/completion、模型结果和全部保存输出；成本总账至少同时列出上述两项与V2实际成本，不能写成只有一次成功成本。

当前没有可供解释SSE到CE传递的新轨迹；不得从准入失败推出模型好坏或省略真正自由前向。
