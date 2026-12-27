"""Read Mole's uninstall plan. Only incomplete installation checks can be retried."""
import hashlib
from collections import Counter
from pathlib import Path
import re

MAX_RETRIES = 3
FILES = "Files to be removed:"
REMOVE = "Personal data to remove:"
KEEP = "Personal data kept:"
PARTIAL = re.compile(r"Shared leftovers kept \((?:some paths unreadable|cannot read .+|other copies unchecked)\)")
SIZE = re.compile(r" · [0-9.]+ ?(?:[KMGTPE]i?)?B$")


def display_path(path):
    home = str(Path.home()) + "/"
    return "~/" + path[len(home):] if path.startswith(home) else path


def row_digest(row):
    return hashlib.sha256(SIZE.sub("", row.strip()).encode()).hexdigest()


class Plan:
    def __init__(self, text, expected):
        shown = re.findall(r"^\d+\. (.+?)  .*?\|\s+Last:", text, re.M)
        if sorted(shown) != sorted(expected) or text.count(FILES) != 1:
            raise ValueError("Unexpected selection")
        self.before, body = text.split(FILES)
        self.blocks = {}
        self.personal = {REMOVE: [], KEEP: []}
        self.notes = []
        lines = self.notes
        for line in body.splitlines():
            line = line.rstrip()
            if not line or line.startswith("Dry run complete;"):
                continue
            heading = line.replace(", press D to choose:", ":")
            if heading in self.personal:
                lines = self.personal[heading]
                continue
            if line.startswith("◎ ") and " · " in line:
                name = line[2:].rsplit(" · ", 1)[0]
                if name not in expected and name.endswith(" [Brew]"):
                    name = name[:-7]
                if name not in expected or name in self.blocks:
                    raise ValueError("Unexpected app heading")
                lines = self.blocks[name] = []
            lines.append(line)
        if not self.blocks and len(expected) == 1:
            self.blocks[next(iter(expected))] = self.notes
            self.notes = []
        if self.blocks.keys() != expected.keys():
            raise ValueError("Missing app")
        for name, path in expected.items():
            checked = [SIZE.sub("", row.strip()[2:]) for row in self.blocks[name]
                       if row.strip().startswith("✓ ")]
            if not checked or checked[0] != display_path(path):
                raise ValueError("Unexpected bundle")

    def warning(self, name):
        for row in self.blocks[name]:
            note = row.strip().lstrip("◎ ").strip()
            if row.startswith(" ") and note.startswith("Shared leftovers kept"):
                return note
        return ""

    def incomplete(self, name):
        return bool(PARTIAL.fullmatch(self.warning(name)))

    def replace(self, name, retry):
        # Mole skips discovery for guarded bundles. Their batch result has no
        # personal entries. Keep the other apps' entries when merging a retry.
        self.blocks[name] = retry.blocks[name]
        self.notes.extend(retry.notes)
        for section, rows in retry.personal.items():
            known = {SIZE.sub("", line.strip()) for line in self.personal[section]}
            for row in rows:
                key = SIZE.sub("", row.strip())
                if key not in known:
                    self.personal[section].append(row)
                    known.add(key)

    def render(self):
        lines = [self.before + FILES, *self.notes]
        for block in self.blocks.values():
            lines.extend(block)
        for section, rows in self.personal.items():
            if rows:
                lines.extend([section, *rows])
        return "\n".join(lines)

    def signature(self):
        # Bind every row to its app or personal-data section without storing
        # literal paths. Keep multiplicity, ignoring display order and sizes.
        def digest(rows):
            return sorted(row_digest(row) for row in rows)
        return {"apps": {name: digest(rows) for name, rows in self.blocks.items()},
                "personal": {section: digest(rows) for section, rows in self.personal.items()},
                "notes": digest(self.notes)}

    def narrowed_apps(self, previous):
        """Accept only a newly guarded, bundle-only result for known apps.

        Every other app must match. Personal paths may disappear but never
        move from kept to removed or expand beyond the reviewed scope.
        """
        current = self.signature()
        if not isinstance(previous, dict) or current["notes"] != previous.get("notes"):
            return []
        if current["apps"].keys() != previous.get("apps", {}).keys():
            return []
        affected = []
        for name, hashes in current["apps"].items():
            old = previous["apps"][name]
            if old == hashes:
                continue
            rows = self.blocks[name]
            if not self.incomplete(name) or len(rows) != 3:
                return []
            header, warning, bundle = rows
            if not (header.startswith("◎ ") and warning.strip() == "◎ " + self.warning(name)
                    and bundle.strip().startswith("✓ ")):
                return []
            # The parser already checked the exact selected bundle path.
            # The only new row allowed is Mole’s incomplete-check warning.
            if Counter(hashes) - Counter(old) != Counter([row_digest(warning)]):
                return []
            affected.append(name)
        for section, hashes in current["personal"].items():
            if Counter(hashes) - Counter(previous["personal"][section]):
                return []
        return affected
