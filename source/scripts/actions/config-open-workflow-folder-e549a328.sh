#!/bin/zsh
# Mole UI
# Action: Open Workflow Path
# Opens an editable part of this Alfred workflow.
export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/sbin:/usr/sbin"

target=workflow
workflow_dir="$(cd "$(dirname "$0")/../.." && pwd)"

case "$target" in
  scripts)
    /usr/bin/open "$workflow_dir/scripts"
    printf "Scripts folder opened"
    ;;
  icons)
    /usr/bin/open "$workflow_dir/icons"
    printf "Icons folder opened"
    ;;
  readme)
    /usr/bin/open -a TextEdit "$workflow_dir/README.md"
    printf "README opened"
    ;;
  *)
    /usr/bin/open "$workflow_dir"
    printf "Workflow folder opened"
    ;;
esac
