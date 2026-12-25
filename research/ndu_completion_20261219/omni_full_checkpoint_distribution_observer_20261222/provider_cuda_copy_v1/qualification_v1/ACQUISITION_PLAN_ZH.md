# 固定官方 wheel 获取计划（未执行）
1. 已检查本任务 a34 完整 325-member 清单和 CUDA candidate 自有目录，没有发现完整 wheel 或目标 ELF；已有 903 B 官方 receipt 和 9,697 B RECORD。未遍历其它缓存。
2. 仅申请 WHEEL_ACQUISITION_REQUEST.json 中的一次普通 HTTPS GET；目标是已在 receipt 中固定的 files.pythonhosted.org URL、2,243,632 B、SHA256 7f82250d7782aa23b6cfe765ecc7db554bd3c2870c43f3d1821f1d18aebf0548。原 RECORD 与期望 ELF 不改。
3. 新目录 /home/qian-qi/.cache/ndu-provider-cuda-byte-duplicate-source-282018167c22-v1/fixed_official_wheel_v1，create-only；一个请求、禁止 redirect/fallback/retry，TLS 默认验证；Content-Length 必须精确，至真实 EOF，完整 SHA 和写后字节复核。
4. 60 s 内门 / H 90 s / 256 MiB / CPU100；最多 4,096 次 bounded read，收到第 2,243,633 byte 即拒绝，不写超额字节；partial 和第一异常保留。
5. 原 wheel 是来源证据，只读 ZIP/ELF 资格不安装、不执行，GPU/模型/云均为零。此次新增 wire 仅属于独立来源获取账，不能默默写进或抬升原 Colab 任务预算。
6. 获取脚本源码已准备，当前未执行。根审读发布并授权才运行一次；失败保持未知/失败，不换 key 重取。
7. 取得实际完整 wheel 后再把 metadata_v1/QUALIFICATION_FREEZE.template.json 中 source_publication 与 fixture_acquisition_verified 绑定到真实资格源码发布和实际获取；其余 source/runtime/path/size/SHA 不变。
8. QUALIFICATION_REQUEST.template.json 已有唯一 key/原路径/60 s H 请求；此模板也不授予执行。根授权后才执行有限 72/288 资格。
