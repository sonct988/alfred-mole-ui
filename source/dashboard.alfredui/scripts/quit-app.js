// Native, explicit per-app consent. Never launch an app or force-quit a document.
ObjC.import('AppKit')
function run(args) {
    const [bid, name, count, amount] = args
    const apps = $.NSRunningApplication.runningApplicationsWithBundleIdentifier(bid)
    if (Number(apps.count) !== 1) return 'skip'
    const app = apps.objectAtIndex(0)
    if (Number(app.activationPolicy) !== 0 || ObjC.unwrap(app.bundleIdentifier) !== bid) return 'skip'
    const host = $.NSApplication.sharedApplication
    const alert = $.NSAlert.alloc.init
    alert.messageText = 'Quit ' + name + ' to clean its cache or logs?'
    alert.informativeText = count + ' selected · ' + amount +
        '\nSave your work first. Quit requests a normal exit, then Mole UI checks the files again. Skip leaves this app and its files alone. You can review the remaining items before moving anything to Trash.'
    alert.addButtonWithTitle('Skip')
    alert.addButtonWithTitle('Quit ' + name)
    host.activateIgnoringOtherApps(true)
    if (Number(alert.runModal) !== 1001) return 'skip'
    if (!app.terminate) return 'skip'
    for (let i = 0; i < 60; i++) {
        if (Number($.NSRunningApplication.runningApplicationsWithBundleIdentifier(bid).count) === 0) return 'closed'
        delay(0.25)
    }
    return 'skip'
}
