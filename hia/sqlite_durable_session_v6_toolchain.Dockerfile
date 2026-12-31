FROM docker.io/library/ubuntu@sha256:59ece4bf6b7ecc5850550e13c2703fd252715fa4b0108bddb402651f68274c4c
ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update \
 && apt-get install --yes --no-install-recommends \
      ca-certificates git python3 libc6-dev \
      gcc-15-x86-64-linux-gnu=15.2.0-16ubuntu1 \
      cpp-15-x86-64-linux-gnu=15.2.0-16ubuntu1 \
      gcc-15-base=15.2.0-16ubuntu1 \
      libgcc-15-dev=15.2.0-16ubuntu1 \
      binutils=2.46-3ubuntu2.2 \
      binutils-x86-64-linux-gnu=2.46-3ubuntu2.2 \
      binutils-common=2.46-3ubuntu2.2 \
      libbinutils=2.46-3ubuntu2.2 \
 && test "$(sha256sum /usr/bin/x86_64-linux-gnu-gcc-15 | cut -d ' ' -f 1)" = b5f1b773a7c733738352000c92a077dc5852a1a2fc6d836b1e411be1e9ec5f88 \
 && test "$(sha256sum /usr/bin/x86_64-linux-gnu-ld.bfd | cut -d ' ' -f 1)" = 0dcc0b9181fe2263dc83173d516728c3894eab796e32c498539dcb778ecfe6ad \
 && test "$(readlink -f /usr/bin/ld)" = /usr/bin/x86_64-linux-gnu-ld.bfd
