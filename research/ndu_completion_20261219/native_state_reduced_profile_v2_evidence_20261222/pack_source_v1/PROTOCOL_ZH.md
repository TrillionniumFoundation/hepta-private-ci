# Native v2 完整公开证据的限定字节封装

## 范围与来源

固定原目录为 `/home/qian-qi/.cache/ndu-native-state-reduced-profile-282018167c22-v2/execution_v1/stages`；由实际目录清单冻结 75 件，71 件公开原件共 331465 B，4 件私有 profile 共 25721 B。
71 件包含全部 30 份完整 command stdout/stderr（build 10、readback 20）、3 个阶段 RESULT、4 份公开 profile 和真实 sealed compile receipt；seal 没有另一个目录。
公开产物保留原始字节。目标执行文件、target/cache 树和旧失败目录均不读取、不归档；61025952 B executable 只引用本轮真实 compile receipt 的身份。
4 件私有 profile 必须仍为单链接普通文件、0600；程序只流式哈希并复核身份，不解码或复制其正文。
公开 JSON 中的 environment_overrides 是已发表的固定 Cargo/runtime 参数；原始继承环境只在排除的 private profile。原 H 凭据不进入归档。

## 待根绑定与执行

根审核/发布本组源后，create-only 写 `transport_v1/ROOT_H_PUBLIC.json`，严格依 `ROOT_H_PUBLIC.schema.json` 白名单。
四阶段原 H 必须全部实际 succeeded/0、complete/durable/terminal confirmed、双 EOF。前三阶段还与保存的 authorization/compile receipt 逐字段一致；readback 由根的真实原 H 绑定，不能从程序 succeeded 倒推。
只填 `EXECUTION_BINDING.template.json` 中 source_manifest_sha256、actual_public.bytes、actual_public.sha256 三个实际值，再保存为 `transport_v1/EXECUTION_BINDING.json`。
`PACK_REQUEST.json` 固定一次 key、Python3.14 -I -S -B、H 60 s/256 MiB/CPU100；内部 50 s，包括前后检查、压缩、回读、最终 fsync 和 stdout flush。
本组交付时仅源码/AST，未调用 packer。执行由根派发；任何失败不换 key 自动重跑，不删 partial。

## 字节与资源门

原件逐项 full SHA/长度、canonical path、无 symlink、普通单链接文件、打开前后 stat 核；75 件首末字节与 stat 一致，完整目录清单也须不变。
源码全部成员及 SOURCE_MANIFEST、解释器、根 H 投影与执行绑定首末核同；未重新声明完整 stdlib/科学环境资格。
tar 固定按名称排序，USTAR、uid/gid/mtime=0、0644，无 links；仅71成员；完整解压后逐名逐字核同。xz 使用 CRC64/preset3，解压内存64 MiB，原 tar 上限1 MiB。
每个写出文件不超过524288 B，累计写出预算4 MiB；任何超限真实失败，不拆分规避既有门。归档大小尚未执行测得。
所有写出 create-only、flush/fsync；前置失败保存于原 H 双流，输出目录创建后尝试写 FAILED.json；超时/I/O失败可能阻止附加诊断，但不覆盖原异常。
只有原 H实际0/完整双EOF、RESULT成功、PACKAGE_MANIFEST全成员身份与archive roundtrip全部成立，才称打包完成；本动作不运行 Cargo/Native/tests。

## 公开输出

预期8件：evidence.tar.xz、RAW_IDENTITIES.json、EXCLUSIONS.json、ACTUAL_EXECUTION.json、SUMMARY.json、README.md、RESULT.json、PACKAGE_MANIFEST.json。
RESULT 中 elapsed_before_result/packed_file_bytes_before_result 是最终文件写入前窗口；stdout 另报含最终写入和回读的总字节/墙钟，不能相加。
本轮保存结果为6案例、103 ready states、30 action IDs、6 initial Host constructors；numeric error/backend/native policy/general recursive NDU 仍未验证。
各原阶段 parent/child 使用窗口分开保留；空间采样只覆盖新 owned root，不能省略仍占空间的历史失败根。
