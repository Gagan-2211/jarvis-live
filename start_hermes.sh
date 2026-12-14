#!/usr/bin/env bash
set -e

export HERMES_HOME="$HOME/JARVIS_LIVE/hermes_data"

cd "$HOME/JARVIS_LIVE/references/hermes-agent"

source ./activate

hermes "$@"
