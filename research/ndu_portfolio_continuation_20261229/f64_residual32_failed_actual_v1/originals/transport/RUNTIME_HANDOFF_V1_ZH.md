# F64 Runtime 交接 V1

本包是源候选，尚无具体RUN、BUILD、provider或科学执行。唯一实际执行owner为runtime_compute；ROOT先审新transport与General的reader窄审，再允许具体元数据BUILD，最后审实际RUN和当前路线。

1. 从本source packet逐字物化science_source的57件与transport的全部文件及TRANSPORT_SOURCE_FREEZE_V1.json；核每件bytes/SHA，保持科学根只含原57件。五个prerequisites原JSON逐字物化，名称与PREREQUISITE_PINS一致。
2. 新建config：复制模板的字段，填写实际绝对路径、当前授权账号、未来remote source.py位置，并将status改为CONCRETE_METADATA_BUILD_CONFIG。config是新原件，先冻结SHA；不覆盖模板。Python3.12只负责元数据打包，0科学。
3. 运行受监督的metadata-only BUILD_BUNDLE.py：--config ABS --config-sha256 SHA --transport-freeze-sha256 SHA。原source AST、父子source closure、57原件、153/274名单和caps均由构建器核对。不执行科学freezer或fixture。完整BUILD原件/失败原件留存。
4. 将实际source.py、PACKET.json、RUN_FREEZE_V1.json、BUILD_RECEIPT及三invocations交ROOT末核。当前profile/installed gate另附实际身份；历史Python/Colab记录只能说明来源。若任何身份或容量不兼容，先停止并版本化处理，不能悄改科学源。
5. 所有路线总计一次science，稳定key ndu-f64-residual32-ca8ebade3ce1-v1。不得因UNKNOWN或provider外层错误自动重发；先对原key只读厘清是否启动。五用户artifact按PLAN明确声明，当前collect的自动平台两流单独计容。
6. 只有终态及ECHILD后收取完整原件。四ZIP和delivery本身create-only；旧科学文件与partial不删、不截断、不补0。没有有效归档或部分缺失时如实失败。
7. 未来纯stdlib READ_COLLECTED输入：具体RUN/delivery及各SHA，四ZIP与delivery同目录，实际平台与host两流，Runtime制作的safe lifecycle JSON及SHA，新的create-only输出路径。reader内部110秒，外部可监督120秒；1CPU/AS512 MiB/FSIZE512 KiB，0科学。完整命令字段见READBACK_INPUT_CONTRACT。
8. ROOT最终验收仍独立核原provider权威状态、原release/collect和唯一执行记录。reader不会把自行提供的safe投影当签名或官方raw原件；private nonce/endpoint/account控制原件不进公开报告。

固定正常链：153 science → 加2日志/CHILD为156 → 加RUN/inclusive manifest为158 actual。允许scientific274、actual288、static96、全stage384。4 ZIP各32 MiB（预写31 MiB），归档总高水83 MiB，worker168 MiB、collect104 MiB。phase180/tree240/outer300，父总285，原supervisor230触发清理。若晚期写盘、flush、close或deadline失败，非零优先于已经写出的暂定passed。

新函数仅stdlib运输/元数据检查；result_checks、case_checks、evidence_view、READ_COLLECTED供General窄peer。它们不导入冻结科学模块，也不重算MNI/MNE、sqrt、log或root。原科学reader和原有理检查由原固定32调用资格完成，不在运输层加第二遍科学。
