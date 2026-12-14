#!/usr/bin/env bash
set -euo pipefail

root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
desktop="$root/interfaces/jarvis-hud/apps/desktop"
native="$desktop/release/linux-unpacked"
profile="$root/hermes_data"
runtime="$root/references/hermes-agent"

if [[ ! -x "$native/Hermes" || ! -r "$native/resources/app.asar" ]]; then
  printf '%s\n' 'The packaged JARVIS desktop build is missing.' >&2
  exit 1
fi

if [[ ! -r "$profile/config.yaml" || ! -x "$runtime/.hermes/bin/hermes" ]]; then
  printf '%s\n' 'JARVIS needs the existing Hermes runtime and hermes_data profile.' >&2
  exit 1
fi

export HERMES_HOME="$profile"
export HERMES_DESKTOP_HERMES_ROOT="$runtime"
export HERMES_DESKTOP_HERMES="$runtime/.hermes/bin/hermes"
export HERMES_DESKTOP_USER_DATA_DIR="$root/interfaces/jarvis-desktop-state"
export HERMES_DESKTOP_CWD="$root/workspace"
unset ELECTRON_DISABLE_SANDBOX ELECTRON_RUN_AS_NODE HERMES_DESKTOP_DEV_SERVER HERMES_DESKTOP_BOOT_FAKE
umask 077

# The unpacked helper is ordinarily owned by the current user. Select
# Chromium's user-namespace sandbox when a root-owned SUID helper is absent.
sandbox_args=()
if [[ ! -u "$native/chrome-sandbox" || "$(stat -c %u -- "$native/chrome-sandbox")" != 0 ]]; then
  sandbox_args+=(--disable-setuid-sandbox)
fi

cd -- "$desktop"
exec "$native/Hermes" "${sandbox_args[@]}" --profile default
