# 固定资格的执行绑定

源码分两批原样发布；实际 source 目录严格保留五文件。被测适配器使用既有 7780B/d7a976707cbd91ec660844786106c9ac33e02f29cebaf37ec2a64ed2296b2091 源副本，位于 source 外。
实际运行时文件 RUNTIME_PACKAGE_FILES.json 为93539B/a72cfeb7ca31ea5edb08ec3ba4ee2ca738c43f44ee227280db365acd126bb04a，覆盖432个已实测文件；不把选定文件身份扩大解释为完整OS或ABI证明。
执行固定 /usr/bin/python3.14 -I -S -B -X pycache_prefix=全新绝对目录，并传入同一路径--pycache；--source-manifest-sha256=d0ed4ec088590ec3cfe3f7a3c93e0835ce1d1aca67d17f0392f62249f8ddbd99。root在发布回读和实际CLI分支读取后绑定唯一H请求，120s/512MiB/CPU100%/nice10，BLAS线程限制为1。
全量19/31与13/3/4调用须实际完成；结果只依据原任务终态、完整日志、产物manifest与首末身份。此文件的计划数字不是运行成功值。
