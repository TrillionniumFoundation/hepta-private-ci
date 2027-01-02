# Root 唯一派发顺序

1. 审查固定16绑定源码和本包完整差异。源准入不代表科学准入。
2. 使用 delivery/STAGE_REQUEST.json 的完整原字 request，在新根/home/qian-qi/HeptaRuntimeTasks/wsp-schur-two-field-original-consumer-bd719729-v1仅派一次 byte-only stage（90s）；保留所有失败前缀，不重放旧704或1408身份。
3. 取回新 INPUT_FREEZE.json 的完整字节及SHA。预期形状五角色 stage_a/exposed64/baseline_cache/direct/bp；各bytes/SHA已在INPUT_REQUIREMENTS固定。actual身份以原stage返回/读回为准。
4. 填 RUNTIME_METADATA_ROOT_ONLY.template.json 的 INPUT_FREEZE SHA，按原copied Python3.12.3名义路径派一次metadata。该脚本仅源码AST/现有解释器与NumPy2.3.5文件身份；不import数值库或评分。
5. Root逐字核新metadata外层exit0与ENVIRONMENT/RUNTIME_OBSERVATION。仅在通过后，将其runtime原字带入新的 RUNTIME_ADMISSION.json，schema hepta.schur-two-field-consumer.runtime-admission.v1，qualified=true，task_model_calls=0。保留原ENVIRONMENT和新admission分别的SHA，不把历史资格当新实际。
6. Root按FINAL_SOURCE_REVIEW模板绑定本source freeze、新input freeze、新runtime admission及两producer成功外层与原baseline成功外层。两fields原producer RESULT SHA和provenance SHA在模板中已固定。只有Root核验后才将 source_review_pass/scientific_execution_admitted置true。
7. 在package根create-only写FINAL_SOURCE_REVIEW、RUNTIME_ADMISSION、EXECUTION_CONFIG；config中的三个完整SHA必须来自这些实际字节。按SCIENCE_ROOT_ONLY模板一次派发。名义python路径保持原venv，使用-I -B，不改解释器为其_base_executable。
8. 科学外层300s/1CPU/768MiB总memory保持原selected704正常ROG合同；worker地址空间512MiB、owner256MiB及各自CPU门原字不变。无需新训练/新输入获取/额外seed。
9. 无论成败保存整个新case、源/输入/准入/metadata/actual_once、所有prefix/tail和外部日志/状态。collector仅另行byte custody，不能升级科学失败。新消费不修改原producer或基线缓存。

原704三个输入路径与本轮两字段路径已固定在STAGING_INPUT_PATHS；stage必须按原SHA读取，不能复原/近似或选别的字段。标签和旧scores仅在两字段共同prediction seal完成后由原reader解码。
