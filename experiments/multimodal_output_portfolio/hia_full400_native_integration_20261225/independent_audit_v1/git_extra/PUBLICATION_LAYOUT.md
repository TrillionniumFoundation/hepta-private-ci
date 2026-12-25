# 完整原件与可读文件

本目录保留较小源码、协议与结果。HIA_Full400_Public_20261225.zip 保存65个完整公开成员，包含两版WORKLOAD、完整v2 qualification与同一native ELF；较大或二进制成员只在ZIP保留，不在松散文件中重复。

核对完整manifest前先解压ZIP。完整实际数组及共同上游模型闭包在ARCHIVE_LOCATOR.json指向的Library原档。RESTORE_INPUTS.py只恢复文件，不运行模型。原失败与成功目录均不得覆盖为新执行。

公开ZIP SHA-256：1f278e582d310a4a169f90a1e95b25c7cf819e6a9f8ab70af060925bf7c49fa4。未松散重复的成员：

- frozen_inputs/native/native.so
- full400_integration_v1/WORKLOAD.json
- full400_integration_v2/WORKLOAD.json
- full400_integration_v2/runs/first_qualification/result/QUALIFICATION.json
