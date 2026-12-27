#!/bin/zsh
# Mole UI
# Action: Confirm Mole CLI Update
# Returns 'go' only when the user confirms.
export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/sbin:/usr/sbin"

message='Update Mole CLI now?'

result=$(/usr/bin/osascript - "$message" <<'APPLESCRIPT'
on run argv
  set messageText to item 1 of argv
  try
    display dialog messageText buttons {"Cancel", "Run"} default button "Run" cancel button "Cancel" with icon caution
    return "go"
  on error
    return "cancel"
  end try
end run
APPLESCRIPT
)

printf "%s" "$result"
