# Mole UI

Clean caches, review project artifacts, inspect disk usage, manage apps, and track live system stats in Alfred.

## Setup

1. Use Alfred 6 with Powerpack and macOS 12 or later.
2. Install the Mole CLI separately: `brew install mole`.
3. Confirm `mo --version` works in Terminal.

## Use

| Module | Keyword |
|---|---|
| Status dashboard | `mo status` or `mo s`, then Return |
| Storage in Status | `mo disk`, then Return |
| Analyze | `mo analyze`, `mo a` |
| Clean & Purge | `mo clean`, `mo c`, `mo purge`, `mo p` |
| Optimize | `mo optimize`, `mo o` |
| Uninstall | `mo u`, then Return, or `mo uninstall` for the menu |
| History, config, diagnostics | `mo history`, `mo config`, `mo diagnostics` |

## Notes

- Keywords choose the initial tab. Use the tab bar while the console is open. Close it with ⌘W before starting a new target.
- Analyze starts at the startup disk. Choose another disk under **Volumes**. Mole can reuse folder sizes. Press **⌘R** on a disk or folder for a fresh scan. On Volumes it refreshes the disk list. Partial means Mole could not measure every item.
- In Finder, select one folder or file, open Alfred Universal Actions and choose **Analyze with Mole**. Files open their parent folder. Right-click an eligible item to review that item alone before moving it to Trash.
- **Clean & Purge** previews caches, project artifacts and Aerial videos together. For selected rows marked **Quit**, choose **Review & quit…**. Save your work. Choose **Skip** to leave that app alone or quit normally and review the remaining files. Locked items stay for review. Disk sizes use decimal units. If an app, file, policy or path check fails, scan again before selecting affected items.
- Follow the vertical guides to browse Clean groups A–Z. **Show N more** loads the next rows. Group checkboxes include eligible hidden rows. Review every selected path and confirm explicitly when the list includes offline website data.
- **Select recommended** replaces all checks with eligible caches, temporary files and logs from the fresh Mole Clean report. **Empty All Trash** is separate and permanent across connected disks.
- In Optimize, run **Preview tasks** and review **Manual steps** if present. Follow the report for skipped Login Items or permission issues. Confirm **Apply optimizations…** only after a successful preview.
- After a successful removal with **Include personal data**, Uninstall checks common bundle-ID paths for remaining data.
- Preview before applying maintenance or uninstalling apps.
- Clean and Analyze move checked items to the Trash after review on macOS with `/usr/bin/trash`.
- This workflow is a control surface and does not bundle Mole.
- Status refreshes every 5 seconds. Refresh manually with <kbd>⌘R</kbd>.
- In Uninstall, use ↑/↓, Space and F to navigate, select and search. Review the live plan before confirming. Personal data is kept by default.
- Use `mo status cpu` and `mo status ram` for process lists with confirmation before termination, or `mo disk <name>` for the classic volume search.
