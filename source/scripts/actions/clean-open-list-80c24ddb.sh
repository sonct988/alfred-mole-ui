#!/bin/zsh
# Mole UI
# Action: Open Clean List
# Opens Mole's clean-list.txt for review.
export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/sbin:/usr/sbin"

list_path="${MOLE_CONFIG_DIR:-$HOME/.config/mole}/clean-list.txt"
mkdir -p "$(dirname "$list_path")"
touch "$list_path"
/usr/bin/open -a TextEdit "$list_path"
printf "Clean list opened"
