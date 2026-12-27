#!/bin/zsh
# Mole UI
# Action: Open Operations Log
# Opens log file: ~/Library/Logs/mole/operations.log
export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/sbin:/usr/sbin"

log_path='~/Library/Logs/mole/operations.log'
log_path="${log_path/#\~/$HOME}"
mkdir -p "$(dirname "$log_path")"
touch "$log_path"
/usr/bin/open -a TextEdit "$log_path"
printf "Opened %s" "$log_path"
