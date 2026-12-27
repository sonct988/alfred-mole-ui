"""Read-only Markdown reports. Keep all path text literal."""
import re


def literal(value):
    text = str(value).replace("\n", " ").strip()
    fence = "`" * (1 + max([len(m) for m in re.findall(r"`+", text)] or [0]))
    return f"{fence} {text} {fence}"


def uninstall(report, names, ok, summary=None):
    title = "Removal preview" if ok else "Incomplete preview"
    parts = [f"## {title}", "  ·  ".join(literal(n) for n in names)]
    if ok:
        paths = [line for line in report.splitlines() if line.strip().startswith("✓")]
        parts.append(f"**{len(names)} selected**   ·   **{len(paths)} listed targets**   ·   No changes yet")
    if not ok:
        parts.append("**Uninstall is disabled.** Check the selection and preview again.")
    if summary:
        parts.append("### Scan results\n" + "\n".join(summary))
    groups = {}
    section = "Scan notes"
    for line in report.splitlines():
        line = line.strip()
        if not line or "DRY RUN MODE" in line or "Dry run complete;" in line or re.search(r"Matched \d+ app", line):
            continue
        if re.match(r"^\d+\. .*\|\s+Last:", line):
            continue
        if line.endswith(":") and len(line) < 100 and not line.startswith(("✓", "/", "~")):
            section = {"Files to be removed:": "Applications and related files",
                       "Personal data to remove:": "Personal data to remove"}.get(line, line[:-1])
            continue
        groups.setdefault(section, []).append(line)
    for section, lines in groups.items():
        parts.append("### " + re.sub(r"[^\w .()/–-]", "", section))
        if section == "Personal data to remove":
            parts.append("**Check these paths carefully.** Settings and documents may be included.")
        entries = []
        for line in lines:
            name, sep, size = line.lstrip("✓◎ ").rpartition(" · ")
            if not sep:
                name = size
            if name.startswith(("/", "~/")):
                # Show the file name for scanning and the exact path for review.
                leaf = name.rstrip("/").rsplit("/", 1)[-1]
                text = "**" + literal(leaf) + "**"
                if sep:
                    text += "  ·  " + literal(size)
                entries.append("- " + text + "  \n  " + literal(name))
                continue
            text = literal(name)
            if sep:
                text += "   ·   **" + re.sub(r"([*\\_\[\]`])", r"\\\1", size) + "**"
            entries.append("- " + text)
        parts.append("\n".join(entries))
    if ok:
        parts.append("**Next step**  ·  Choose Uninstall… to recheck these paths. Confirm only after reviewing the live plan.")
    return "\n\n".join(parts)


def amount(value):
    # Mole's human-readable clean-list uses SI. Preserve explicitly binary units.
    match=re.match(r"(\d+(?:\.\d+)?)\s*([KMGTPE]?)(I?)B\b",value.upper())
    if not match:
        return None
    base=1024 if match[3] else 1000
    return round(float(match[1])*base**" KMGTPE".index(match[2] or " "))


def size(n):
    """Decimal disk space with the same rounding thresholds as Mole."""
    n=max(0,round(n))
    for unit,decimals in [('B',0),('KB',0),('MB',1),('GB',2),('TB',2),('PB',2)]:
        if n < 1000-0.5*10**(-decimals):
            scale=10**decimals
            return f"{int(n*scale+0.5)/scale:.{decimals}f} {unit}"
        n/=1000
    return f"{n:.2f} EB"
