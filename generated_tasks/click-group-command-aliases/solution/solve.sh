#!/bin/bash
set -euo pipefail
cd '/workspace/click'
git apply --check /solution/reference.patch
git apply /solution/reference.patch
