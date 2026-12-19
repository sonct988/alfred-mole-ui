#!/bin/zsh
# Mole UI
# Action: Install Mole CLI Help
# Opens Terminal and runs: printf 'Install Mole CLI\n\n'; printf 'Recommended Homebrew command:\n  brew install mole\n\n'; printf 'After installation, run:\n  mo --version\n  mo --help\n\n'; printf 'Upstream project: https://github.com/tw93/mole\n'
export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/sbin:/usr/sbin"

command_to_run='printf '"'"'Install Mole CLI\n\n'"'"'; printf '"'"'Recommended Homebrew command:\n  brew install mole\n\n'"'"'; printf '"'"'After installation, run:\n  mo --version\n  mo --help\n\n'"'"'; printf '"'"'Upstream project: https://github.com/tw93/mole\n'"'"''

/usr/bin/osascript - "$command_to_run" <<'APPLESCRIPT'
on run argv
  set commandText to item 1 of argv
  tell application "Terminal"
    activate
    do script commandText
  end tell
end run
APPLESCRIPT
