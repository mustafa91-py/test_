from __future__ import annotations

import re
from datetime import datetime, timedelta
from pathlib import Path

from bootstrap import ensure_dependencies
if not ensure_dependencies():
    raise SystemExit("Dependency installation failed.")

from config import (
    TASKS_FILE,
    AUTONOMOUS_HOURS,
    MAX_STEPS,
    MAX_SAME_FAILURES,
    SUMMARY_EVERY_STEPS,
    MODEL,
    CONTEXT_SIZE,
)
from db_manager import (
    init_db, log_step, log_task_event, log_summary,
    search_memory, learn_new, completed_tasks, installs,
)
from llm_service import ask_agent, unload_agent
from tools import (
    list_dir, read_file, write_file, delete_file, run_command,
    rollback_action, search_web, search_code, index_project, hardware_status,
)
from prompts import MASTER_AGENT_PROMPT, SUMMARY_PROMPT, PLAN_PROMPT


def tag(text, name, default=""):
    m = re.search(rf"<{name}>(.*?)</{name}>", text or "", re.DOTALL | re.IGNORECASE)
    return m.group(1).strip() if m else default


def read_tasks():
    try:
        return Path(TASKS_FILE).read_text(encoding="utf-8")
    except Exception:
        return ""


def get_current_task():
    for line in read_tasks().splitlines():
        m = re.match(r"^- \[ \] Adım (\d+):\s*(.+)$", line.strip())
        if m:
            return int(m.group(1)), m.group(2).strip()
    return None, None


def get_task_count():
    return sum(
        1 for line in read_tasks().splitlines()
        if re.match(r"^- \[[ xX]\] Adım \d+:", line.strip())
    )


def create_plan(goal):
    prompt = f"""
{MASTER_AGENT_PROMPT}

MANDATORY FIRST ACTION:
Create TASKS.md before ANY implementation.

USER GOAL:
<USER_TASK>
{goal}
</USER_TASK>

{PLAN_PROMPT}

Return only:
<STATE>PLAN</STATE>
<COMMAND>WRITE</COMMAND>
<PARAM>TASKS.md</PARAM>
<INSTRUCTION>complete TASKS.md content</INSTRUCTION>
"""
    response = ask_agent(prompt, max_tokens=2800, ctx=CONTEXT_SIZE)

    command = tag(response, "COMMAND").upper()
    param = tag(response, "PARAM")
    instruction = tag(response, "INSTRUCTION")

    if command == "WRITE" and param.upper() == "TASKS.MD" and instruction:
        result = write_file("TASKS.md", instruction)
    else:
        fallback = f"""# LocalForge Master Plan

Created: {datetime.now().isoformat(timespec='seconds')}

## User Goal
{goal}

## Tasks
- [ ] Adım 1: Inspect the project and define exact requirements.
- [ ] Adım 2: Search relevant code using semantic RAG.
- [ ] Adım 3: Decide architecture and affected files.
- [ ] Adım 4: Implement the core functionality.
- [ ] Adım 5: Create or update tests.
- [ ] Adım 6: Run focused tests.
- [ ] Adım 7: Analyze and fix failures.
- [ ] Adım 8: Run the broader test suite.
- [ ] Adım 9: Fix integration regressions.
- [ ] Adım 10: Review edge cases and error handling.
- [ ] Adım 11: Review types and documentation.
- [ ] Adım 12: Perform final verification.

## Autonomous State
- Current task: 1
"""
        result = write_file("TASKS.md", fallback)

    if result.startswith("ERROR"):
        raise RuntimeError(result)

    count = get_task_count()
    if not 10 <= count <= 15:
        raise RuntimeError(f"TASKS.md contains {count} tasks; expected 10-15.")

    return result


def mark_task(task_id, skipped=False, detail=""):
    text = read_tasks()
    pattern = re.compile(rf"^- \[[ xX]\] Adım {task_id}:\s*(.+)$")
    lines = []
    found = False

    for line in text.splitlines():
        match = pattern.match(line.strip())
        if match:
            suffix = " [SKIPPED]" if skipped else ""
            lines.append(f"- [X] Adım {task_id}: {match.group(1)}{suffix}")
            found = True
        else:
            lines.append(line)

    if not found:
        return f"ERROR: task {task_id} not found"

    result = write_file("TASKS.md", "\n".join(lines) + "\n")
    if result.startswith("ERROR"):
        return result

    status = "SKIPPED" if skipped else "DONE"
    log_task_event(task_id, status, detail)
    return f"TASK {task_id} {status}"


def update_current_task(task_id):
    text = read_tasks()
    lines = []
    changed = False
    for line in text.splitlines():
        if line.startswith("- Current task:"):
            lines.append(f"- Current task: {task_id if task_id is not None else 'NONE'}")
            changed = True
        else:
            lines.append(line)
    if not changed:
        lines.extend(["", "## Autonomous State", f"- Current task: {task_id}"])
    write_file("TASKS.md", "\n".join(lines) + "\n")


def summarize(goal, step, task_id, title, events):
    prompt = (
        f"{SUMMARY_PROMPT}\n\n"
        f"GOAL:\n{goal}\n"
        f"STEP={step}\nCURRENT TASK={task_id}: {title}\n\n"
        f"TASKS.MD:\n{read_tasks()}\n\n"
        f"RECENT EVENTS:\n" + "\n".join(events[-18:])
    )
    response = ask_agent(prompt, max_tokens=1500, ctx=min(CONTEXT_SIZE, 6144))
    log_summary(step, response)
    return response


def dispatch(command, param, instruction, task_id):
    command = command.upper()
    if command == "LIST":
        return list_dir()
    if command == "READ":
        return read_file(param)
    if command == "SEARCH_CODE":
        return search_code(param)
    if command == "SEARCH_WEB":
        return search_web(param)
    if command in {"CMD", "TEST"}:
        return run_command(param or "python -m pytest -q")
    if command == "WRITE":
        return write_file(param, instruction)
    if command == "DELETE":
        return delete_file(param)
    if command == "SEARCH_MEMORY":
        return search_memory(param)
    if command == "LEARN":
        return learn_new(param, instruction)
    if command == "ROLLBACK":
        return rollback_action()
    if command == "STATUS":
        return hardware_status()
    if command == "TASK_DONE":
        target = int(param) if param.isdigit() else task_id
        return mark_task(target, False, instruction) if target is not None else "ERROR: no task id"
    if command == "SKIP_TASK":
        target = int(param) if param.isdigit() else task_id
        return mark_task(target, True, instruction) if target is not None else "ERROR: no task id"
    if command == "DONE":
        return "DONE"
    return f"ERROR: invalid command {command}"


def run_agent():
    init_db()

    print("=" * 78)
    print("LOCALFORGE — QWEN TASK-DRIVEN MASTER AGENT")
    print(f"MODEL: {MODEL}")
    print("=" * 78)

    goal = input("Görev:\n> ").strip()
    if not goal:
        return

    if len(goal) > 12000:
        goal = goal[:12000]
        print("[INPUT] Long input truncated to 12000 characters.")

    started = datetime.now()
    deadline = started + timedelta(hours=AUTONOMOUS_HOURS)

    events = []
    failure_counts = {}
    state_summary = ""

    print("\n[1/5] PLAN — TASKS.md oluşturuluyor...")
    try:
        result = create_plan(goal)
        print(result)
        events.append("PLAN: " + result)
    except Exception as exc:
        print("[FATAL] TASKS.md oluşturulamadı:", exc)
        print("No implementation was executed.")
        return

    print(f"[PLAN] {get_task_count()} tasks created.")
    print("\n[2/5] RAG — project indexing...")
    try:
        status = index_project()
        print(status)
        events.append("RAG: " + status)
    except Exception as exc:
        events.append(f"RAG ERROR: {exc}")
        print("[RAG ERROR]", exc)

    for step in range(1, MAX_STEPS + 1):
        if datetime.now() >= deadline:
            events.append("Autonomous 5-hour deadline reached.")
            break

        task_id, task_title = get_current_task()
        if task_id is None:
            print("[TASKS] All tasks complete.")
            break

        update_current_task(task_id)

        if step == 1 or step % SUMMARY_EVERY_STEPS == 0:
            state_summary = summarize(
                goal, step, task_id, task_title, events
            )

        controller_prompt = f"""
{MASTER_AGENT_PROMPT}

IMPORTANT:
The plan has already been created.
Do NOT create a new plan.
TASKS.md is the authoritative source of task order.

USER GOAL:
{goal}

CURRENT TASK:
Adım {task_id}: {task_title}

TASKS.MD:
{read_tasks()}

STATE SUMMARY:
{state_summary}

RECENT EVENTS:
{chr(10).join(events[-15:])}

Work ONLY on the current unchecked task.
Do not jump ahead.
Use TASK_DONE only when the current step has evidence of completion.
"""
        response = ask_agent(
            controller_prompt,
            max_tokens=3200,
            ctx=CONTEXT_SIZE,
        )

        state = tag(response, "STATE", "IMPLEMENT").upper()
        command = tag(response, "COMMAND", "").upper()
        param = tag(response, "PARAM", "")
        instruction = tag(response, "INSTRUCTION", "")

        if command == "DONE":
            remaining, _ = get_current_task()
            if remaining is None:
                result = "DONE"
                log_step(step, "MASTER", task_id, "DONE", result)
                events.append(result)
                break
            result = f"ERROR: DONE rejected; task {remaining} remains open."
        else:
            result = dispatch(command, param, instruction, task_id)

        log_step(
            step,
            "MASTER",
            task_id,
            f"{state}: {command} {param}",
            result,
        )
        events.append(
            f"STEP {step}: task={task_id} state={state} "
            f"command={command} result={result[:900]}"
        )

        key = f"{task_id}:{command}:{param}".lower()
        failed = (
            result.startswith("ERROR")
            or result.startswith("[ERROR")
            or "CONNECTION ERROR" in result
        )

        if failed:
            failure_counts[key] = failure_counts.get(key, 0) + 1
            if failure_counts[key] >= MAX_SAME_FAILURES:
                skip = mark_task(
                    task_id,
                    skipped=True,
                    detail=f"Rabbit-hole prevention after {MAX_SAME_FAILURES} repeated failures.",
                )
                events.append(skip)
                print("[RABBIT-HOLE]", skip)
                print("[OLLAMA FLUSH]", unload_agent())
                failure_counts.pop(key, None)
        else:
            failure_counts.pop(key, None)

        if command == "TASK_DONE" and result.startswith("TASK"):
            next_id, _ = get_current_task()
            update_current_task(next_id)

            try:
                events.append("RAG REFRESH: " + index_project())
            except Exception as exc:
                events.append(f"RAG REFRESH ERROR: {exc}")

            print("[OLLAMA FLUSH]", unload_agent())

    report = f"""# LocalForge Final Report

Generated: {datetime.now().isoformat(timespec='seconds')}
Model: {MODEL}

## Goal
{goal}

## TASKS.md
{read_tasks()}

## Task Events
{completed_tasks()}

## Installed Packages
{installs()}

## Runtime Events
{chr(10).join(events[-120:])}
"""
    write_file("FINAL_REPORT.md", report)
    print("[FINAL UNLOAD]", unload_agent())
    print("LocalForge finished.")


if __name__ == "__main__":
    run_agent()
