# Finite belief V2：唯一原科学执行与完整原件

**结果：固定资格已实际执行一次，28 次 update、8 个独立整数参考、20 个预期拒绝全部满足原协议。** 原 Runtime 作业、科学子进程及独立原件读回均退出0。本目录记录执行结果；上级目录的0/0预检及SOURCE_ONLY源元数据继续保留其历史身份。

## 精确身份

| 项目 | 记录 |
|---|---|
| 批准源 | b5bbcca1086f261bd3dd78cebd44ad149c9d3a2c |
| 原科学源 | f6e3c9529bd8f1e450b5b7be42dfb9327211b1cc |
| 源冻结 SHA256 | 2b1a24363ef39d49be046b4e9a3e0388d740b3a8e0aa361f1109e16d32bce201 |
| APPROVED_RUN SHA256 | 00584d675bd47bc481b5b869df84b245546f35850d07feb0a43e457ab989826f |
| 实际 Runtime job | 1a2c9c6db28-13a23-1f9，host rog |
| 唯一请求键 | b949-finite-v2-scientific-28case-20261230-r1 |
| 输出 ZIP | 139489 bytes；a6dc2061d8c798cea146c477da4675abe2f99f2e7ec7580049e667444590af61 |
| 输出 ZIP Git blob | 7e624859a31e5b15db21eef6a5bdaecffb87ef8c |
| 原冻结源 ZIP | 139029 bytes；4999ab087c4801469df363dba0666cd872550891d16fa20a2760bd2857ccf359 |

批准仅改变原RUN草案中的两项：run_admitted=true与review_status=ROOT_FINAL_RUN_REVIEW_PASSED。原文按create-only上传并完整读回后，仅把原模板的一处SHA占位替换为实际批准文件SHA。SCIENCE_REQUEST.json、SCIENCE_LAUNCH_ORIGINAL.json与两个批准文件的上传/读回原回执保留这条关系。

原作业launch为reused=false、audit_recorded=true；终态succeeded、exit0、无timeout、无automatic_retry。原Runtime stdout127 bytes、stderr0；科学自身stdout/stderr均0。所有日志完整且durable，无截断。没有新key重跑，没有改case，没有触碰原quadratic未知作业。

## 实际数量及接受门

| 项目 | 实际结果 |
|---|---|
| 固定case | P01–P08与R01–R20，共28 |
| 原core.update调用 | 28 |
| 独立整数参考计算 | 8 |
| 预期拒绝 | 20 |
| case接受检查 | 28/28 |
| P07额外update | 0 |
| candidate原记录 | 28 |
| REFERENCE_CHECK原记录 | 28；其中8整数比较、20拒绝检查 |
| 输出原件 | 111件，包含manifest合计1618392 bytes |
| 来源前后 | 外层全部47件完全相同；原科学入口验证43件审定源 |

原QUALIFICATION的durable_reference_results=28指28个检查记录，**不是28次整数参考计算**；work_at_end.reference_cases和result.independent_integer_cases均为8。

以下条件联合通过：原Runtime exit0、原科学child exit0、QUALIFICATION.passed、TERMINAL_GATE.passed、完整含自身的ARTIFACT_MANIFEST、精确正常111件名单、47件来源前后相同、ZIP CRC与所有成员身份相同，以及归档后和最终报告后的90秒期限门。TERMINAL_GATE保留其“manifest_and_post_retention_check_still_pending”字段；后续原manifest、supervisor归档/报告门及实际exit0完成联合接受，没有改写较早原件。

111件均在SCIENCE_OUTPUT_ORIGINALS.zip内，包含全部case输入、candidate原结果、整数/拒绝检查、P07外部突变记录和计数。originals/另保留11份顶层报告以便直接阅读；它不是完整case目录的替代品。

## 环境、时限及范围

实际科学进程为Python3.14.4，解释器SHA与批准相同。原入口实际将affinity缩为[0]、AS软硬界设为256 MiB、CPU软硬界设为60/65秒、单文件FSIZE设为2 MiB。该资格不创建新的子进程。外层Runtime的512 MiB监督cgroup与科学自身AS限制保持区分，科学报告没有把它冒写为已核验的aggregate RSS。

原报告记录：

- 科学含保留、最终报告前：0.2518564609927125秒。
- supervisor归档后：0.38597592298174277秒。
- supervisor最终stdout：0.38744111300911754秒。

这些是本次过程的原始elapsed记录，不是模型训练速度、泛化性能、吞吐基准或physical_cost估计；physical_cost仍为null。原60/90/120预算、Runtime110秒加原8秒宽限未改变。

该结果只资格化 **EXACT_FINITE_SYNTHETIC_JOINT_MODEL_ONLY**。natural_kernel_error、learned_prior_error、calibration_coverage、physical_cost、integer_limb_work仍未知；model_calls、native_calls、weight_updates、numerical_root_calls均0。没有接入真实encoder或critic，没有从此推出自然任务收益、BP替代或foundation model训练优势。

## 独立原件读回

INDEPENDENT_READBACK.json由verify_originals.py实际读取已经完成的包产生，原执行回执保留在INDEPENDENT_VERIFICATION_EXECUTION.json。其检查包括：

- 两个完整ZIP的SHA、唯一安全路径、CRC和全部成员原字节。
- Runtime分块运输的独立chunk SHA和版本一致性。
- 输出111件与批准allowlist完全相等；每件、数量及含manifest总字节限额。
- manifest逐件身份、外部manifest自身身份，以及单独读回的报告与ZIP完全一致。
- 28个input seal、全部candidate seal及对应reference/check绑定；P07不增加update。
- 47件外层来源与43件科学来源前后相同；冻结SOURCE_ONLY元数据不改。
- 解释器/环境、原始终态、固定28/8/20计数和范围字段。

该读回只解析已存在原件、核SHA/CRC/字段关系，**没有导入科学模块、构造case、再次调用update或整数参考**。完整结果SHA为30a107e81727c572b02f409fd235466d5b13539178fae10684ed26f906179c51；实际执行的读取脚本SHA为40ec238c8aac8e37a9657d22e46eff78af7826e556a901ed898f1432cf8d5b02。

如需要复查，应把verify_originals.py、READBACK_INPUT.json、两个ZIP、LITERAL_ARTIFACT_ALLOWLIST.json与SOURCE_TRANSPORT_MANIFEST.json复制到新的空读回目录，再执行读取脚本。脚本以create-only方式导出原件与读回报告，防止覆盖历史证据；它不接受科学执行参数。

## 主要路径

RESULT_INDEX.json是本次执行索引；SUPERVISOR_RESULT.json、PROCESS_EXIT.json、SCIENCE_LAUNCH_INTENT.json和SCIENCE_STATUS_ORIGINAL.json提供原运行关系。originals/QUALIFICATION.json、originals/TERMINAL_GATE.json、originals/ARTIFACT_MANIFEST.json保留原始科学接受门。SCIENCE_OUTPUT_ORIGINALS.zip保留全部111件，FROZEN_SOURCE_ORIGINAL.zip保留原47件。

ROG原目录及durable job保留；本次独立读回目录为/tmp/provider-finite-belief-science-readback-b949-20261230-r1。所有交付原件以本Git提交为持久身份，不依赖临时目录继续存在。
