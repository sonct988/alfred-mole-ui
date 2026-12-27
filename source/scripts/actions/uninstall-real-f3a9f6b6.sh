#!/bin/zsh
# Mole UI
# Action: Run Real App Uninstall
# Opens Terminal and runs: sudo -v && mo uninstall
export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/sbin:/usr/sbin"

command_to_run='sudo -v && mo uninstall'

/usr/bin/osascript - "$command_to_run" <<'APPLESCRIPT'
on run argv
  set commandText to item 1 of argv
  tell application "Terminal"
    activate
    do script commandText
  end tell
end run
APPLESCRIPT
