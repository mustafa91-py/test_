from __future__ import annotations
import re
from datetime import datetime


def parse_plan_tasks(raw_content: str):
    tasks = []
    for raw in raw_content.splitlines():
        line = raw.strip()
        if not line:
            continue

        patterns = [
            r"^- \[[ xX]\]\s*Adım\s*(\d+)\s*:\s*(.+)$",
            r"^#{0,6}\s*(\d+)\s*[\.\)]\s+(.+)$",
            r"^(\d+)\s*[-:]\s+(.+)$",
        ]
        for pattern in patterns:
            m = re.match(pattern, line, re.I)
            if m:
                tasks.append((int(m.group(1)), m.group(2).strip()))
                break

    unique = {}
    for number, title in tasks:
        if number not in unique and title:
            unique[number] = title
    return [(n, unique[n]) for n in sorted(unique)]


def normalize_tasks_markdown(goal: str, raw_plan: str):
    tasks = parse_plan_tasks(raw_plan)
    if not 10 <= len(tasks) <= 15:
        return None

    lines = [
        "# LocalForge Master Plan",
        "",
        f"Created: {datetime.now().isoformat(timespec='seconds')}",
        "",
        "## User Goal",
        goal,
        "",
        "## Tasks",
    ]
    lines.extend(f"- [ ] Adım {n}: {title}" for n, title in tasks)
    lines.extend(["", "## Autonomous State", "- Current task: 1"])
    return "\n".join(lines) + "\n"
