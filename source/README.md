# Mole UI for Alfred

Type `mo` in Alfred and press Return on a result. Use the tabs to switch views while the window is open. The appearance button lets you choose Light, Dark or Auto to follow macOS.

| Shortcut | Action |
|---|---|
| `mo c` | Review caches and project files |
| `mo u` | Preview an uninstall |
| `mo o` | Review maintenance tasks |
| `mo a` | Explore disk usage |
| `mo s` or `mo disk` | Check system activity or storage |
| `mo h` | View history and logs |
| `mo cfg` | Review exclusions or open this guide |
| `mo d` | Check your Mole installation |

## Uninstall

Select one or more apps. Use **⌘F** to search, the arrow keys to move and Space to toggle a checkbox. Click a column heading to sort and click again to reverse the order.

1. Check **Include personal data**. It starts off and remembers your last choice. Personal data can include settings, saved games and documents.
2. Choose **Preview files…** to inspect the proposed removal. Large apps can take several minutes. If Mole cannot finish checking for other installations, it retries each affected app up to three times. **Cancel scan** stops the preview.
3. Review the paths and warnings. **Incomplete** means some related files may remain. Shared or protected files can stay on disk even when you include personal data.
4. Choose **Uninstall…** within 30 minutes of the completed preview. Mole checks the plan again. **Reduced removal scope** lists apps whose related data will stay on disk. Cancel to scan again if you want to include those files. Additional removal targets require another preview.
5. Review the final list and choose **Confirm removal** within 10 minutes, or cancel. Watch for a macOS prompt for each app. Authenticate only in macOS. Finder has up to 90 seconds for each request to move an app to Trash.

If removal stops, check the report for apps that remain or were skipped. Check Applications and Trash before retrying. After removal with personal data, Mole UI reports leftovers it finds in common locations. Some shared or renamed files may be difficult to identify.

## Clean & Purge

Save your work, then choose **Scan for cleanup**. Expand groups to inspect their contents. Selecting a group includes eligible rows hidden by filters, collapsed sections or pagination. **Select recommended** replaces your selection, including hidden checks.

- **Protected** and **In use** items stay locked. Close the relevant app and rescan if necessary.
- **Possible app leftovers** are for review only. Check them in Finder. An app may still be installed on another volume, and a container may hold documents or saved games.
- **Review & quit…** lets you skip an app or ask it to quit. Cancelling the move leaves any apps that already quit closed.
- Check project files and browser storage carefully. Projects may need rebuilding, and websites may lose offline data.

Review the selected paths before moving anything to Trash. **Empty All Trash** is a separate action that permanently deletes the contents of Trash on all connected disks.

## Analyze

Use **Volumes** to choose a disk. Select a folder in the map or list to explore it. **Partial** means some usage could not be measured. To start with a Finder selection, choose **Analyze with Mole** in Alfred’s Universal Actions.

Check items within one folder. Changing folders clears the selection. The context menu applies only to the item you clicked. Moving a folder to Trash includes its contents.

## Optimize

Choose **Preview tasks** and check skipped or failed items. If there are tasks to apply, review and confirm within five minutes. Follow any **Manual steps** in the report. To change exclusions, use `mo cfg` and preview again.

## Status

Type `mo s` for a quick overview. Choose **Open Status Dashboard** for live metrics. Use **⌘R** to refresh. Save your work before stopping a process in the CPU or RAM list. Stopping a process can close the entire app.

## Troubleshooting

- Mole UI requires Alfred 6 with Powerpack, macOS 12 or later, Python 3 and the [Mole CLI](https://github.com/tw93/Mole). Install Mole with `brew install mole` and check `mo --version` in Terminal.
- If Alfred cannot find Mole, use `mo d` to check the command path. Clean and Analyze require `/usr/bin/trash` to move items.
- If a scan is incomplete, check the warnings and the relevant permissions in System Settings → Privacy & Security. Use `mo h` to review logs before repeating an action.
