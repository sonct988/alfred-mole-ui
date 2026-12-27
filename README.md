# Mole UI for Alfred

Clean caches, review project artifacts, inspect disk usage, manage apps, and track live system stats in Alfred.

Mole UI is an independent Alfred 6 workflow for the [Mole CLI](https://github.com/tw93/Mole). It brings five dashboard views into one window. The project grew out of [Mole Console Visual](https://github.com/sonct988/mole-console-visual).

[Download Mole UI 1.0.0](https://github.com/sonct988/alfred-mole-ui/raw/refs/heads/main/Mole%20UI.alfredworkflow) · [Screenshot gallery](docs/screenshots.md) · [Workflow guide](source/README.md)

![The mo menu in Alfred with Status, Analyze, Clean & Purge, Optimize, Uninstall, History, Config and Diagnostics](docs/images/main-menu.png)

**Quick Status.** Type `mo s` to see CPU, memory, storage, network and power directly in Alfred. Press Return on **Open Status Dashboard** for the full view.

**Light, Dark or Auto.** Use the appearance button in the dashboard to pick a theme or follow macOS. [See Light and Dark compared](docs/screenshots.md#light-and-dark).

## Install

1. Use Alfred 6 with Powerpack on macOS 12 or later. Make sure `python3` is available in Alfred’s environment.
2. Install Mole separately with `brew install mole`, then check `mo --version` in Terminal.
3. Open the downloaded `Mole UI.alfredworkflow` in Alfred and choose **Import**. Type `mo` to open the menu. If Mole Console Visual is enabled, disable it or give it a different keyword.

## Shortcuts

| In Alfred | What opens |
|---|---|
| `mo s` | Check CPU, memory, storage, network and power in Alfred. Press Return on **Open Status Dashboard** for the full view. |
| `mo c` or `mo purge` | Review caches, project artifacts and other cleanup candidates. |
| `mo u` | Preview apps and related files. Check the saved **Include personal data** setting before each removal. |
| `mo o` | Preview maintenance tasks and review manual steps. |
| `mo a` | Explore disk usage as a treemap. Select a file or folder in Finder to start from **Analyze with Mole** in Universal Actions. |
| `mo h`, `mo cfg`, `mo d` | Open history, configuration and diagnostics. |

## Uninstall

Choose **Preview files…** to see what Mole found. If Mole cannot finish checking for other installations, it retries each affected app up to three times. You have 30 minutes to review the preview and 10 minutes to confirm after the final check. **Reduced removal scope** means Mole will keep related data for the named apps. Cancel if you want to scan again.

Finder may ask you to authenticate for each app. If removal stops, check the per-app report, Applications and Trash before retrying. [Read the full workflow guide](source/README.md#uninstall).

## Clean & Purge

![Clean & Purge shows expandable categories, with locked cache entries marked In use or Protected](docs/images/clean-purge.jpg)

In Clean, review the full selection before moving files to the Trash. A group checkbox includes eligible items beyond the visible rows. Browser storage can include offline website data and requires explicit confirmation. Clean and Analyze need `/usr/bin/trash` to move files.

## Credits and license

Thanks to [Tw93](https://github.com/tw93) and the [Mole CLI contributors](https://github.com/tw93/Mole) for the command-line tool. Thanks to [Chris Grieser](https://github.com/chrisgrieser) for [Alfred Atop](https://github.com/chrisgrieser/alfred-atop), which inspired the CPU and RAM process views.

See the [MIT license](LICENSE) for project-owned code and the [credits and asset notice](source/NOTICE.md).
