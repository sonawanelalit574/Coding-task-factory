#!/bin/bash
set -u

mkdir -p /logs/verifier
if python -m pytest -q '/tests/test_feature.py' '/workspace/click/tests/test_commands.py' '/workspace/click/tests/test_formatting.py'; then
    printf '1\n' > /logs/verifier/reward.txt
else
    printf '0\n' > /logs/verifier/reward.txt
    exit 1
fi
