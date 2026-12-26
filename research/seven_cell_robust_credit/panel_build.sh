#!/usr/bin/env bash
set -euo pipefail
tandem=$1
removal=$2
work=$3
mkdir "$work"
set -euo pipefail
(
cd "$tandem"
echo "ebd2ac9798fddc86c34bcdce4619f11b17beb35eeda607a96176ad5170f0e06c  tandem_cells.o" | sha256sum -c -
)
(
cd "$removal"
echo "8c0c83e76609fc68f7ffe2b4039da83d732d506d13e43cef429073a8d98a865f  removal_cells.o" | sha256sum -c -
)
g++ -std=c++20 -O3 -Wall -Wextra -Werror panel_client.cpp "$tandem/tandem_cells.o" "$removal/removal_cells.o" -o "$work/panel_client"
