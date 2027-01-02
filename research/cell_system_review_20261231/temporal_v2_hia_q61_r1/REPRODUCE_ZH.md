# 离线复跑与证据读取

## 平台和资源

实际R1在Linux x86-64、Python 3.14.4完成，需要Python标准库、GNU ld，以及允许原runner进行mmap RW→RX、prctl和resource设置。无需联网或GPU。三个通用runner均使用显式CLI路径参数，适合Linux CPU环境；没有实际Colab执行声明。

runner/execute_all.py保留本次ROG身份，只作原执行orchestration证据。新平台/新执行必须使用新目录和新身份，不能直接复用其中的ROG execution id。已启动作业按原durable job/idempotency查询，不因日志延迟而新开重复任务。

## 来源准备

可用完整冻结输入包（位置和SHA见README），或从固定dc7c2d编译器checkout取得COMPILER_SOURCE_EXPORT.json中257份源文件。builder逐份校验Git blob、SHA256、长度，并检查实际加载模块。保留原pyproject.toml及5份ABI/support JSON；否则原编译器resource lookup会落到hepta/_data，正是历史R0两次构建失败的原因。

输入包是gzip JSON，files每项含relative path、UTF-8 content、bytes和sha256；input_manifest含原清单。先核对整个包SHA，再核对每项UTF-8 bytes，拒绝绝对路径、..、重复路径和已存在目标；解包至新私有目录。精确原解包命令保留在工作区custody和ROG原durable job中。它是partial source export，不是完整Git checkout或Cargo产品构建。

最小提交reference/toolchain.json与原固定文件逐字节一致。冻结R2参考结果位于同级temporal_v2_credit_r2/RESULT_R2.json；对应SHA为f67020e949a4ba690a884dc265672e90614b19439eeafc53e2ad049c4298eacc。runner拒绝不匹配的参考字节。

## 通用调用

以下变量由调用者选择，输出目录必须尚不存在。不得沿用本次R1身份或覆盖原结果：

```sh
python3 -I -S -B runner/build_native.py \
  --hepta-root "$Q61_COMPILER_SOURCE_ROOT" \
  --source-export COMPILER_SOURCE_EXPORT.json \
  --toolchain reference/toolchain.json \
  --kernel kernel/temporal_q61_scalar.hepta \
  --output "$Q61_BUILD_OUTPUT" \
  --execution-id "$Q61_NEW_EXECUTION_ID" \
  --execution-site "$Q61_NEW_EXECUTION_SITE"

python3 -I -S -B runner/verify_native.py \
  --build "$Q61_BUILD_OUTPUT" \
  --retained-r2 ../temporal_v2_credit_r2/RESULT_R2.json \
  --output "$Q61_NATIVE_OUTPUT"

python3 -I -S -B runner/verify_official.py \
  --hepta-root "$Q61_COMPILER_SOURCE_ROOT" \
  --build "$Q61_BUILD_OUTPUT" \
  --output "$Q61_OBSERVER_OUTPUT"
```

远端build另传--remote-execution；本地不传，以保持收据准确。先确认build的status=passed和fresh_B1_B2_B3_match_locked_bytes=true，再执行验证。失败记录保留，不覆盖重试；修订后选择新执行身份。

批次在fresh process中设置256MiB地址空间、10秒CPU、8MiB stack、16MiB文件、32descriptors和禁core。不要直接在已加载大Notebook运行时的主解释器内runpy此runner。

## 字节身份与计数

三个原结果文件在最小提交中分别更名为BUILD_RESULT_R1.json、RESULT_NATIVE_R1.json、ORIGINAL_OBSERVER_RESULT_R1.json，内容未改。INPUT_MANIFEST_R1.json是本次实际远端输入布局，包含完整导出源码；不声称最小提交自身包含所有这些输入文件。

读取JSON应用支持精确整数的解析器，例如Python json。Q61状态和u64时钟可能超过2^53；不能用JavaScript Number解析后再序列化并声称原字节/动作身份不变。原结果和归档按bytes保存。

重复相同16条合成历史只增加跨执行复核，不增加独立任务样本。原native batch4108次、原观察器10次是物理调用数，不是4118项独立任务。源、结果、摘要、原owner收费和未来收益是不同证据域。
