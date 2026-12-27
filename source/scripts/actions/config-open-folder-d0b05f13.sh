#!/bin/zsh
# Mole UI
# Action: Open Mole Config Folder
# Opens Mole's user configuration folder.
export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/sbin:/usr/sbin"

config_dir="${MOLE_CONFIG_DIR:-$HOME/.config/mole}"
mkdir -p "$config_dir"
/usr/bin/open "$config_dir"
printf "Mole config folder opened"
