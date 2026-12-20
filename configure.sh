#!/bin/bash
# Point every script at your work folder: replaces the placeholder /path/to/work in experiments/ and figures/.
# Usage: bash configure.sh /absolute/path/to/work
set -eo pipefail
W=${1:?usage: bash configure.sh /absolute/path/to/work}
case "$W" in /*) ;; *) echo "give an absolute path"; exit 1;; esac
cd "$(dirname "$0")"
grep -rl --null '/path/to/work' experiments figures | xargs -0 -r sed -i "s#/path/to/work#${W%/}#g"
echo "work folder set to ${W%/}"
