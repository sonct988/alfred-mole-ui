#!/bin/zsh
# Mole UI
# Action: Confirm Uninstall
# Returns 'go' only when the user confirms.
export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/sbin:/usr/sbin"

message='Open Mole Uninstall in Terminal? Review the app and prompts there before removing anything.'

result=$(/usr/bin/osascript - "$message" <<'APPLESCRIPT'
on run argv
  set messageText to item 1 of argv
  try
    display dialog messageText buttons {"Cancel", "Open Terminal"} default button "Cancel" cancel button "Cancel" with icon caution
    return "go"
  on error
    return "cancel"
  end try
end run
APPLESCRIPT
)

printf "%s" "$result"
