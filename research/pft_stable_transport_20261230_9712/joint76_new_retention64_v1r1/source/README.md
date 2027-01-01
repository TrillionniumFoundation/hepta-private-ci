# Joint76 retention64 source-only package

本包准备64条原创、预声明类别输入的后续保持验证。不是已完成实验。旧joint76 candidate、旧native88来源与reused模块未修改。

完整说明：EXECUTION_PROTOCOL_V1_ZH.md；产物上界：ARTIFACT_BOUND_V1_ZH.md；机器合同：PROTOCOL_V1.json。

## 输入

所有源文件与data必须按SOURCE_FREEZE_V1.json原字节放在同一source目录。四个外部资产已在retention64_inputs.py/PROTOCOL中硬绑定。PATHS.json必须仅有四个键model/tokenizer/tokenizer_config/candidate_rows，对应已取得、全SHA验证、无symlink的绝对路径。它只承载路径，不能改输入身份。

data三件是小型来源/fixture记录，不含新prefix结果或新F32权重构造。prior exposure的240记录/76种前缀是原两科学JSON的元数据投影；不用重新读旧NPZ或checkpoint做筛选。

## 主线程审阅后的唯一接口

```text
python -I -B retention64_outer.py \
  --inputs /ABS/PATHS.json \
  --inputs-sha256 EXACT_PATHS_SHA256 \
  --freeze-sha256 EXACT_SOURCE_FREEZE_SHA256 \
  --out /ABS/CREATE_ONLY_NEW_OUTPUT
```

这里只给接口，不是本次已执行命令。不得先调用driver试跑、重复分词、重跑旧资格或任意增加模型调用。owner进程与输入文件必须由正常HeptaRuntime资源路线提供。

正常transport wrapper尚需主线程绑定固定公开URL/可复用原资产路径、实际runtime、source包与最终Colab可执行.py大小。该byte-only装配不准修改科学source/freeze或将执行代码藏入不计codecap的数据。模型文件等现存同SHA资产优先复用；不自动安装、重下载、换模型或重试。

## 输出

主收取对象是RESULTS_ARCHIVE.zip（ZIP_STORED，≤30MiB）与OUTER_RECEIPT.json（≤262144 B）。archive中完整保留四个32调用NPZ、每次原生full-vocab logit、hidden、局部call_ids及全局映射、完整科学结果和所有已观察raw小文件；完整source/data也保留。原生KL报告为近似，严格1/5000 gate按精确F32差执行。

completed_negative是完整、可审查的负保持结果，不是需要重试的执行错误。token冲突/来源错配/隐藏或outside变化/不完整128次/预算/恢复失败为failed，partial原件保留。不得从部分通过样本推断本轮全部通过。

## 准备状态

源作者没有import、AST、compile、tokenize、model/array execution或cloud调用；只做文本作者化、固定Git来源读取、SHA/bytes及来源JSON元数据投影。没有额外资格suite。独立peer和Root终审后才可能准入一次实际；这份README不授权执行。

R1只修失败raw inventory完整性声明，并澄清历史fixture说明及最后RESULTS写入计量边界；原64输入和科学路径不变。详见R1_INVENTORY_AMENDMENT_V1_ZH.md。
