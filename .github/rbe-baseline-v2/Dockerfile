# Explicit new baseline; no equivalence to historical mbolin491 images is asserted.
ARG TARGETARCH
FROM docker.io/library/ubuntu@sha256:b7521181b30c566b297c6b60a0a59124213353c05552c67c76285ffef2866486 AS ubuntu-amd64
ADD --checksum=sha256:3905bd406a0b4cc5fbe69843dca96fc7937fed6109164a6d56335fbf61187120 https://github.com/meta/dotslash/releases/download/v0.5.8/dotslash-ubuntu-22.04.x86_64.tar.gz /tmp/hepta-dotslash.tar.gz
FROM docker.io/library/ubuntu@sha256:0441d7a15b4d567b3e581c598cea45bd2f38cb2834c3b706550c8bebf075064f AS ubuntu-arm64
ADD --checksum=sha256:70aeb5c4642f3887e17252ef140b80c5bad95e697899cca5beadef40abdf4bec https://github.com/meta/dotslash/releases/download/v0.5.8/dotslash-ubuntu-22.04.aarch64.tar.gz /tmp/hepta-dotslash.tar.gz
FROM ubuntu-${TARGETARCH}

USER root
ADD --checksum=sha256:6feae1120bdccd6ed2c8895b965f83868e6d9bbe02ea95a37c1546ac86608364 https://snapshot.ubuntu.com/ubuntu/20261204T000000Z/pool/main/c/ca-certificates/ca-certificates_20261130ubuntu0.24.04.1_all.deb /tmp/hepta-bootstrap-ca.deb
RUN ["/usr/bin/dpkg-deb", "--extract", "/tmp/hepta-bootstrap-ca.deb", "/tmp/hepta-bootstrap-ca"]
RUN ["/bin/sh", "-ec", "cat /tmp/hepta-bootstrap-ca/usr/share/ca-certificates/mozilla/*.crt > /tmp/hepta-bootstrap-ca.crt"]
COPY --chmod=0444 .github/rbe-baseline-v2/ubuntu.sources /etc/apt/sources.list.d/ubuntu.sources
COPY --chmod=0444 .github/rbe-baseline-v2/release-sha256.txt /tmp/hepta-release-sha256.txt
RUN ["/usr/bin/apt-get", "-o", "Acquire::https::CaInfo=/tmp/hepta-bootstrap-ca.crt", "update"]
RUN ["/usr/bin/sha256sum", "--check", "/tmp/hepta-release-sha256.txt"]
RUN ["/usr/bin/env", "DEBIAN_FRONTEND=noninteractive", "LC_ALL=C", "/usr/bin/apt-get", "-o", "Acquire::https::CaInfo=/tmp/hepta-bootstrap-ca.crt", "install", "-y", "--no-install-recommends", "curl", "git", "python3", "ca-certificates", "gcc", "libc6-dev"]
RUN ["/usr/bin/install", "-d", "-o", "0", "-g", "0", "-m", "0555", "/usr/local/share/hepta-rbe-baseline-v2", "/usr/local/lib/hepta-rbe-openssh"]
COPY --chmod=0444 .github/rbe-baseline-v2/inputs.json .github/rbe-baseline-v2/prepare_baseline.py /usr/local/share/hepta-rbe-baseline-v2/
RUN ["/usr/bin/python3", "-I", "-B", "/usr/local/share/hepta-rbe-baseline-v2/prepare_baseline.py", "install"]
RUN ["/usr/bin/rm", "-rf", "/tmp/hepta-bootstrap-ca.deb", "/tmp/hepta-bootstrap-ca", "/tmp/hepta-bootstrap-ca.crt", "/tmp/hepta-release-sha256.txt", "/tmp/hepta-dotslash.tar.gz", "/var/lib/apt/lists"]

WORKDIR /workspace
COPY --chmod=0444 .github/rbe-openssh/image_prepare.py .github/rbe-openssh/tool_supply.py /usr/local/lib/hepta-rbe-openssh/
RUN ["/usr/bin/python3", "-I", "-B", "/usr/local/lib/hepta-rbe-openssh/image_prepare.py", "install"]
USER ubuntu
RUN ["/usr/bin/python3", "-I", "-B", "/usr/local/share/hepta-rbe-baseline-v2/prepare_baseline.py", "smoke"]
RUN ["/usr/bin/python3", "-I", "-B", "/usr/local/lib/hepta-rbe-openssh/image_prepare.py", "qualify"]
USER root
RUN ["/usr/bin/install", "-o", "0", "-g", "0", "-m", "0444", "/tmp/hepta-rbe-new-baseline-smoke.json", "/usr/local/share/hepta-rbe-baseline-v2/smoke.json"]
RUN ["/usr/bin/install", "-o", "0", "-g", "0", "-m", "0444", "/tmp/hepta-rbe-openssh-tool-test.json", "/usr/local/share/hepta-rbe-openssh/tool-test.json"]
RUN ["/usr/bin/rm", "--", "/tmp/hepta-rbe-new-baseline-smoke.json", "/tmp/hepta-rbe-openssh-tool-test.json"]
USER ubuntu
WORKDIR /workspace
