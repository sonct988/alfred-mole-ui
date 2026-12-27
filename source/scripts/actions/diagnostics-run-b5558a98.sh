#!/bin/zsh
# Mole UI
# Action: Run Diagnostics
# Opens Terminal and runs: printf 'Mole UI Diagnostics\n\n'; printf 'mo path: '; command -v mo || true; printf '\nMole version:\n'; mo --version || true; printf '\nPATH:\n%s\n\n' "$PATH"; printf 'Mole help:\n'; mo --help || true; printf '\nstatus json:\n'; mo status --json || true
export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/sbin:/usr/sbin"

command_to_run='printf '"'"'Mole UI Diagnostics\n\n'"'"'; printf '"'"'mo path: '"'"'; command -v mo || true; printf '"'"'\nMole version:\n'"'"'; mo --version || true; printf '"'"'\nPATH:\n%s\n\n'"'"' "$PATH"; printf '"'"'Mole help:\n'"'"'; mo --help || true; printf '"'"'\nstatus json:\n'"'"'; mo status --json || true'

/usr/bin/osascript - "$command_to_run" <<'APPLESCRIPT'
on run argv
  set commandText to item 1 of argv
  tell application "Terminal"
    activate
    do script commandText
  end tell
end run
APPLESCRIPT
