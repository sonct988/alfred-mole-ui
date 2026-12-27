#!/bin/zsh
# Mole UI
# Action: Status Help
# Opens Terminal and runs: mo status --help
export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/sbin:/usr/sbin"

command_to_run='mo status --help'

/usr/bin/osascript - "$command_to_run" <<'APPLESCRIPT'
on run argv
  set commandText to item 1 of argv
  tell application "Terminal"
    activate
    do script commandText
  end tell
end run
APPLESCRIPT
