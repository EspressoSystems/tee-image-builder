#!/usr/bin/env bash
# A CAS build has its own identity even when its app image is unchanged.
# Usage: bash scripts/cas-release-tag.sh CHAIN APP_IMAGE CONFIG_HASH RUN_ID ATTEMPT
set -euo pipefail

CHAIN=${1:?chain required}
APP_IMAGE=${2:?CAS app image required}
CONFIG_HASH=${3:?config hash required}
RUN_ID=${4:?workflow run ID required}
ATTEMPT=${5:?workflow run attempt required}

if [[ ! "$CHAIN" =~ ^[a-z0-9][a-z0-9-]*$ ||
      ! "$CONFIG_HASH" =~ ^[a-f0-9]{64}$ ||
      ! "$RUN_ID" =~ ^[1-9][0-9]*$ || ! "$ATTEMPT" =~ ^[1-9][0-9]*$ ]]; then
  echo "Invalid CAS release identity inputs" >&2
  exit 1
fi

APP_HASH=$(printf '%s' "$APP_IMAGE" | sha256sum | cut -d' ' -f1)
TAG="${CHAIN}-cas${APP_HASH:0:12}-cfg${CONFIG_HASH:0:12}-r${RUN_ID}-a${ATTEMPT}"
if (( ${#TAG} > 128 )); then
  echo "CAS release identity exceeds Docker's 128-character tag limit" >&2
  exit 1
fi
printf '%s\n' "$TAG"
