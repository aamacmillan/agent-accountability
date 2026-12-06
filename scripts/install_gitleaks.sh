#!/usr/bin/env bash
# Download a pinned gitleaks binary and verify it against the published SHA-256.
# Usage: scripts/install_gitleaks.sh [install_dir]
set -euo pipefail

version="8.30.1"
# SHA-256 of gitleaks_8.30.1_linux_x64.tar.gz as published with the GitHub release.
expected="551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb"
file="gitleaks_${version}_linux_x64.tar.gz"
url="https://github.com/gitleaks/gitleaks/releases/download/v${version}/${file}"
install_dir="${1:-${PWD}/.gitleaks-bin}"

workdir="$(mktemp -d)"
trap 'rm -rf "$workdir"' EXIT

curl -sSLf -o "${workdir}/${file}" "${url}"
echo "${expected}  ${file}" | (cd "${workdir}" && sha256sum -c -)
tar -xzf "${workdir}/${file}" -C "${workdir}" gitleaks
mkdir -p "${install_dir}"
install -m 0755 "${workdir}/gitleaks" "${install_dir}/gitleaks"
"${install_dir}/gitleaks" version
