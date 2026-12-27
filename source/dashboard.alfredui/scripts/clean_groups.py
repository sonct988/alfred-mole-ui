"""Build Clean's display groups without changing the scanned paths or their policy."""
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
import re
import unicodedata

import care
import extended
import inventory
import reports
from selection import symbol


FIRST_PAGE = 30
MORE_ROWS = 50
AI_NAMES = {'com.openai.codex': 'Codex', 'com.openai.chat': 'ChatGPT',
            'com.anthropic.claudefordesktop': 'Claude'}
BROWSER_NAMES = {
    'CocCoc/Browser': 'Cốc Cốc',
    'Google/Chrome': 'Google Chrome',
    'Google/Chrome Beta': 'Google Chrome Beta',
    'BraveSoftware/Brave-Browser': 'Brave',
    'Arc/User Data': 'Arc',
}
LIBRARY_ROOTS = ('Application Support', 'Caches', 'Containers', 'Group Containers',
                 'HTTPStorages', 'Logs', 'Saved Application State', 'WebKit')


@dataclass
class Group:
    key: str
    title: str
    items: list
    children: list = field(default_factory=list)


def folded(value):
    return ''.join(c for c in unicodedata.normalize('NFKD', value.casefold())
                   if not unicodedata.combining(c))


def sort_key(value):
    return tuple(int(part) if i % 2 else part
                 for i, part in enumerate(re.split(r'([0-9]+)', folded(value), flags=re.ASCII)))


def leaf_title(row, source=''):
    title = row.get('title') or (Path(row['path']).name if row['detail'] else row['path'])
    prefix, sep, suffix = title.partition(' · ')
    if source and sep and (AI_NAMES.get(prefix, prefix) == source or row['group'] == extended.BROWSER):
        return suffix
    return title


def browser_name(path, label):
    for vendor in sorted(extended.CHROMIUM, key=len, reverse=True):
        for root in ('Library/Caches', 'Library/Application Support'):
            if f'/{root}/{vendor}/' in path:
                return BROWSER_NAMES.get(vendor, vendor.split('/')[0])
    return {'CocCoc': 'Cốc Cốc', 'Google': 'Google Chrome'}.get(label, label)


def source_name(group, row):
    path = row['path']
    title, sep, _ = row.get('title', '').partition(' · ')
    if group == extended.BROWSER:
        return browser_name(path, title)
    if group in (care.AERIAL, 'Skipped and protected'):
        return ''
    if group == care.PURGE:
        # Use the project path so unrelated projects with the same name stay apart.
        return str(Path(path).parent)
    if group == extended.INSTALL:
        return Path(path).parent.name
    if group == extended.AI and title in AI_NAMES:
        return AI_NAMES[title]
    if sep:
        return title
    parts = re.split(r'/Library/(?:' + '|'.join(LIBRARY_ROOTS) + r')/', path, maxsplit=1)
    if len(parts) == 2:
        return parts[1].split('/', 1)[0]
    return ''


def display_source(group, source):
    if group == care.PURGE:
        home = str(Path.home()) + '/'
        return '~/' + source[len(home):] if source.startswith(home) else source
    return source


def group_tree(data):
    by_category = defaultdict(list)
    for index, row in enumerate(data['rows']):
        by_category[row['group']].append((index, row))
    groups = []
    for index, name in sorted(enumerate(data['groups']), key=lambda item: sort_key(item[1])):
        key = 'g' + str(index)
        by_source = defaultdict(list)
        items = sorted(by_category[name], key=lambda item: (sort_key(leaf_title(item[1])),
                                                             sort_key(item[1]['path'])))
        for item in items:
            by_source[source_name(name, item[1])].append(item)
        children = []
        for i, (source, members) in enumerate(by_source.items()):
            if source and (len(members) > 1 or name == extended.BROWSER):
                label = display_source(name, source)
                members.sort(key=lambda item: (sort_key(leaf_title(item[1], label)), sort_key(item[1]['path'])))
                children.append(Group(f's{index}.{i}', label, members))
            else:
                children.extend(members)
        children.sort(key=lambda item: sort_key(item.title if isinstance(item, Group) else leaf_title(item[1])))
        groups.append(Group(key, name, items, children))
    return groups


def bulk_rows(group):
    return [row for _, row in group.items if row['identity'] and not row['hint'].startswith('Quit ')]


def matching_children(group, query, category=''):
    children = group.children if group.key.startswith('g') else group.items
    if not query:
        return children
    heading = folded(category + ' ' + group.title)
    if all(word in heading for word in query):
        return children
    found = []
    for item in children:
        if isinstance(item, Group):
            if matching_children(item, query, group.title):
                found.append(item)
        else:
            _, row = item
            searchable = folded(f"{heading} {leaf_title(row)} {row['path']}")
            if all(word in searchable for word in query):
                found.append(item)
    return found


def tree_cell(depth, fields):
    """Select the native layout for this row and draw its ancestor guides."""
    local = {'groupTitle', 'groupDetail', 'mark', 'expand', 'treeArrow'}
    suffix = str(depth) if depth else ''
    cell = {f'treeDepth{i}.hidden': i != depth for i in range(3)}
    cell.update({f'treeGuide{i}.hidden': i > depth for i in (1, 2)})
    for key, value in fields.items():
        component, dot, property_name = key.partition('.')
        name = component + suffix if component in local else component
        cell[name + dot + property_name] = value
    return cell


def group_cell(group, depth, category, opened, child_count, incomplete):
    items = [row for _, row in group.items]
    valid = [row for row in items if row['identity']]
    chosen = [row for row in valid if row['picked']]
    bulk = bulk_rows(group)
    marked = sum(row['picked'] for row in bulk)
    locked = len(items) - len(valid)
    quitting = len(valid) - len(bulk)
    failed = [row['hint'] for row in items if row['hint'] in care.UNVERIFIED]
    found = sum(row['bytes'] for row in items)
    size = reports.size(found)
    if items and all(row['detail'] == 'Size unavailable' for row in items):
        size = 'Size unavailable'
    subtitle = f'{len(chosen)} checked · {len(bulk)} selectable · {locked} locked'
    if quitting:
        subtitle += f' · {quitting} need quit'
    if failed:
        subtitle += f' · {len(failed)} unverified · Scan again'
    if category == extended.BROWSER and valid:
        subtitle += ' · May clear offline data'
    if category == inventory.TRASH:
        subtitle = 'Local size · Expand to review in Finder or empty separately'
    elif category in inventory.OBSERVE and items:
        subtitle = f'{len(items)} entries · Review only'
    if not items:
        subtitle = 'Check read access and scan again' if incomplete else 'No items found'
    elif incomplete:
        subtitle = 'Partial scan · ' + subtitle
    total = reports.size(sum(row['bytes'] for row in valid))
    amount = reports.size(sum(row['bytes'] for row in chosen))
    right = f'{amount} / {total}' if valid else size if items and category != 'Skipped and protected' else '—'
    tick = 'square'
    if not bulk:
        tick = 'hand.tap' if quitting else 'lock'
    elif marked:
        tick = 'checkmark.square.fill' if marked == len(bulk) else 'minus.square.fill'
    mark = f'{"Deselect" if bulk and marked == len(bulk) else "Select"} {len(bulk)} eligible items, including hidden rows'
    if not bulk:
        mark = 'Select items that need quit individually' if quitting else 'Review only'
    elif quitting:
        mark += f' · {quitting} need quit and are selected individually'
    action = ('Collapse ' if opened else 'Expand ') + group.title
    source = 'Allocated on disk' if all(row.get('extra') for row in items) else 'Estimate including rounded CLI sizes'
    detail = f'{action} · {source}: {found:,} bytes' if found else action
    return tree_cell(depth, {'uid': group.key, 'key': group.key, 'groupTitle.text': group.title,
            'groupDetail.text': subtitle, 'groupSize.text': right,
            'mark.image': symbol(tick), 'mark.enabled': bool(bulk), 'mark.hidden': False,
            'mark.tooltip': mark, 'mark.accessibility.label': mark,
            'expand.hidden': not child_count, 'expand.tooltip': detail, 'expand.accessibility.label': action,
            'treeArrow.image': dict(symbol('chevron.down' if opened else 'chevron.right'), size={'width':10,'height':10}),
            'treeArrow.hidden': not child_count, 'treeArrow.tooltip': action,
            'treeArrow.accessibility.label': action, 'disclose.hidden': True})


def leaf_cell(item, depth, source=''):
    index, row = item
    path = row['path']
    title = leaf_title(row, source)
    home = str(Path.home()) + '/'
    shown = '~/' + path[len(home):] if path.startswith(home) else path
    mark = ('Deselect' if row['picked'] else 'Select') + ' ' + title if row['identity'] else row['hint']
    detail = f"{path} · {row['bytes']:,} bytes on disk" if row.get('extra') else path
    if row['detail'] == 'Size unavailable':
        detail = f"{path} · Size unavailable"
    reveal = 'Reveal in Finder'
    icon = 'folder'
    right = (row['hint'] + '   ' + row['detail']).strip()
    opens = row['group'] in (inventory.APPS, inventory.TRASH)
    if opens:
        reveal, icon = ('Open app', 'arrow.up.forward.app') if row['group'] == inventory.APPS else ('Review Trash', 'trash')
        right = reveal + '…   ' + row['detail']
    return tree_cell(depth, {'uid': str(index), 'key': str(index), 'groupTitle.text': title,
            'groupDetail.text': shown if row['detail'] else row['hint'], 'groupSize.text': right,
            'mark.image': symbol('checkmark.square.fill' if row['picked'] else 'square' if row['identity'] else 'lock'),
            'mark.enabled': bool(row['identity']), 'mark.hidden': False,
            'mark.tooltip': mark, 'mark.accessibility.label': mark,
            'expand.hidden': not opens, 'expand.tooltip': reveal if opens else detail,
            'expand.accessibility.label': reveal, 'treeArrow.hidden': True, 'disclose.hidden': not bool(row['detail']),
            'disclose.image': symbol(icon), 'disclose.tooltip': reveal + ' · ' + detail,
            'disclose.accessibility.label': reveal + ' · ' + title})


def more_cell(group, depth, remaining):
    key = 'p' + group.key
    title = f'Show {min(MORE_ROWS, remaining)} more'
    description = f'{title} in {group.title}'
    return tree_cell(depth, {'uid': key, 'key': key, 'groupTitle.text': title,
            'groupDetail.text': '', 'groupSize.text': f'{remaining} remaining',
            'mark.hidden': True, 'mark.enabled': False, 'expand.hidden': False,
            'expand.tooltip': description, 'expand.accessibility.label': description,
            'treeArrow.hidden': False,
            'treeArrow.image': dict(symbol('chevron.down'), size={'width':10,'height':10}),
            'treeArrow.tooltip': description, 'treeArrow.accessibility.label': description,
            'disclose.hidden': True})


def list_cells(data, query='', groups=None):
    words = folded(query).split()
    expanded = data.get('expanded', [])
    limits = data.get('pageLimits', {})
    incomplete = data.get('incomplete', [])
    cells = []

    def append_group(group, depth, category, children):
        opened = group.key in expanded
        cells.append(group_cell(group, depth, category, opened, len(children), category in incomplete))
        if not opened:
            return
        limit = limits.get(group.key, FIRST_PAGE)
        for item in children[:limit]:
            if isinstance(item, Group):
                append_group(item, depth + 1, category, matching_children(item, words, category))
            else:
                cells.append(leaf_cell(item, depth + 1, group.title if depth else ''))
        if len(children) > limit:
            cells.append(more_cell(group, depth + 1, len(children) - limit))

    for group in group_tree(data) if groups is None else groups:
        children = matching_children(group, words)
        if words and not children and not all(word in folded(group.title) for word in words):
            continue
        append_group(group, 0, group.title, children)
    return cells
