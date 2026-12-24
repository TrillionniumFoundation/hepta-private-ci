# V3 完整隔离源码交接
根：/home/qian-qi/.cache/ndu-hia-evaluate-abi-output-repair-282018167c22-v3。V1/V2 均保留；本组未执行 Git、物化、import/AST、31 方法、Core/Native/HIA。
唯一语义修复是 tree_identities 的严格 symlink 最终解析：循环、缺目标、解析链出 TREE 拒绝；原词法门不删，完整 parent/patched/资格首末均调用同一门。
review_v3/V2_TO_V3.patch 为 44 行、+7/-3；其中三个 ROOT 改为本新目录，其余四行是 resolved containment 与原 deadline 检查。20 个执行输入中17个原字节不变，包括完整16件core和owned_command。
preparation_v1/EXECUTION_BINDINGS.json：3754 B / c311edb5b5a254c52ac870bcc875dedbbf3654ad243d18dbc4291d7aca1aaac6。
preparation_v1/MATERIALIZE_REQUEST.json：510 B / b966d05088718cce0884e6f6e1a64d9f864f8337e4b4aa07686c90a384dae6f5，key ndu-hia-fixed-parent-materialize-17a779bd-282018167c22-v3；600s内门/660sH/2GiB/CPU200。
preparation_v1/QUALIFICATION_REQUEST.template.json：545 B / 3fcd9915c438d8e13db02365280e11a4ceb181f2cddd5ffcb0d745183ecb49bf，key ndu-hia-evaluate-abi-output-isolated-282018167c22-v3；120s共用内门/150sH/512MiB/CPU100，仅args[5]待根填实际物化RESULT SHA。
全固定父为Hepta17a779bd834e64f50acdef296e2813e9d23daea1；无已核本地对象库，走正常HTTPS exact commit获取。完整 tracked tree/object、patch重建、首末实际字节门全部保留；不能裁剪失败树后宣称完整。
资格仍为原31个方法，FakePopen/killpg不执行真实HIA。新的真实12+4流程另行准备且不会续跑原失败flow17+；本包不给安装或切换live runtime权限。
最终源码清单 SOURCE_MANIFEST.json 与 PUBLISH_GROUPS.json；完整旧service/runner review副本不作为新大文件发布，仍使用已审固定父patch。根独占发布和实际请求派发。
