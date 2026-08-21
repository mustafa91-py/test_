from __future__ import annotations

import re
import sys
import time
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
    init_db,
    log_step,
    log_task_event,
    log_summary,
    search_memory,
    learn_new,
    completed_tasks,
    installs,
)
from llm_service import ask_agent, unload_agent
from tools import (
    list_dir,
    read_file,
    write_file,
    delete_file,
    run_command,
    rollback_action,
    search_web,
    search_code,
    index_project,
    hardware_status,
    verify_full_project,
)
from prompts import MASTER_AGENT_PROMPT, SUMMARY_PROMPT, PLAN_PROMPT
from plan_parser import parse_plan_tasks, normalize_tasks_markdown


# ------------------------------------------------------------
# Terminal
# ------------------------------------------------------------

def terminal_banner(title: str) -> None:
    print("\n" + "=" * 90, flush=True)
    print(f"[{datetime.now():%H:%M:%S}] {title}", flush=True)
    print("=" * 90, flush=True)


def event(label: str, value: str = "") -> None:
    print(f"[{datetime.now():%H:%M:%S}] {label}: {value}", flush=True)


def show(label: str, value) -> None:
    print(f"\n----- {label} BEGIN -----", flush=True)
    print(str(value).rstrip(), flush=True)
    print(f"----- {label} END -----", flush=True)


# ------------------------------------------------------------
# XML parsing
# ------------------------------------------------------------

def tag(text: str, name: str, default: str = "") -> str:
    match = re.search(
        rf"<{name}>(.*?)</{name}>",
        text or "",
        re.DOTALL | re.IGNORECASE,
    )
    return match.group(1).strip() if match else default


# ------------------------------------------------------------
# TASKS.md
# ------------------------------------------------------------

def read_tasks() -> str:
    try:
        return Path(TASKS_FILE).read_text(encoding="utf-8")
    except Exception:
        return ""


def show_tasks() -> None:
    show("TASKS.md CURRENT", read_tasks() or "(missing)")


def current_task():
    for line in read_tasks().splitlines():
        match = re.match(r"^- \[ \] Adım (\d+):\s*(.+)$", line.strip())
        if match:
            return int(match.group(1)), match.group(2).strip()
    return None, None


def task_count() -> int:
    return len(parse_plan_tasks(read_tasks()))


def set_current_task(task_id) -> None:
    text = read_tasks()
    lines = []
    replaced = False

    for line in text.splitlines():
        if line.startswith("- Current task:"):
            value = task_id if task_id is not None else "NONE"
            lines.append(f"- Current task: {value}")
            replaced = True
        else:
            lines.append(line)

    if not replaced:
        lines.extend(
            [
                "",
                "## Autonomous State",
                f"- Current task: {task_id}",
            ]
        )

    write_file("TASKS.md", "\n".join(lines) + "\n")


def update_task(task_id: int, skipped: bool, detail: str) -> str:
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


# ------------------------------------------------------------
# Adaptive planning
# ------------------------------------------------------------

def estimate_plan_size(goal: str) -> int:
    text = (goal or "").lower()

    complex_terms = (
        "migrate",
        "refactor",
        "architecture",
        "api",
        "database",
        "authentication",
        "deploy",
        "integration",
        "docker",
        "framework",
        "server",
        "multiple files",
        "multi-file",
    )

    if any(term in text for term in complex_terms):
        return 12

    if len(text.split()) <= 12:
        return 7

    return 9


def create_fallback_plan(goal: str) -> str:
    if estimate_plan_size(goal) <= 9:
        tasks = [
            "Inspect the project and define exact requirements.",
            "Search relevant code with semantic RAG.",
            "Decide the minimal implementation and affected files.",
            "Implement the functionality.",
            "Create or update tests and run them.",
            "Fix failures and rerun verification.",
            "Final review and verification.",
        ]
    else:
        tasks = [
            "Inspect the project and define exact requirements.",
            "Search relevant code with semantic RAG.",
            "Decide architecture and affected files.",
            "Implement the core functionality.",
            "Create or update tests.",
            "Run focused tests.",
            "Analyze and fix failures.",
            "Run the broader test suite.",
            "Fix integration regressions.",
            "Review edge cases and error handling.",
            "Review type hints and documentation.",
            "Perform final verification.",
        ]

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

    for index, title in enumerate(tasks, 1):
        lines.append(f"- [ ] Adım {index}: {title}")

    lines.extend(
        [
            "",
            "## Autonomous State",
            "- Current task: 1",
            f"- Started: {datetime.now().isoformat(timespec='seconds')}",
        ]
    )
    return "\n".join(lines) + "\n"


def create_plan(goal: str) -> None:
    prompt = f"""
{MASTER_AGENT_PROMPT}

MANDATORY FIRST ACTION:
Create TASKS.md before any implementation.

USER GOAL:
<USER_TASK>
{goal}
</USER_TASK>

{PLAN_PROMPT}

Return an ordered numbered plan.
For simple tasks use about 6-9 steps.
For complex tasks use 10-15 steps.
Do not write application source code.
"""

    event("PLAN", "calling Qwen")
    started = time.perf_counter()

    response = ask_agent(
        prompt,
        max_tokens=2800,
        ctx=CONTEXT_SIZE,
    )

    event("PLAN LATENCY", f"{time.perf_counter() - started:.2f}s")
    show("QWEN PLAN", response)

    raw_plan = tag(response, "CONTENT") or response
    normalized = normalize_tasks_markdown(goal, raw_plan)

    if normalized is None:
        event("PLAN FORMAT", "unusable plan; deterministic fallback used")
        normalized = create_fallback_plan(goal)

    result = write_file("TASKS.md", normalized)
    if result.startswith("ERROR"):
        raise RuntimeError(result)

    count = task_count()
    minimum = 10 if estimate_plan_size(goal) >= 10 else 6

    if not minimum <= count <= 15:
        raise RuntimeError(
            f"TASKS.md has {count} tasks; expected {minimum}-15."
        )

    event("TASK COUNT", str(count))
    show("NORMALIZED TASKS", normalized)
    show_tasks()


# ------------------------------------------------------------
# Agent state / anti-loop
# ------------------------------------------------------------

def action_signature(task_id, command, param) -> str:
    return (
        f"{task_id}:"
        f"{(command or '').strip().upper()}:"
        f"{(param or '').strip().replace(chr(92), '/').lower()}"
    )


def is_forbidden_action(command: str, param: str) -> bool:
    return (
        (command or "").strip().upper() == "READ"
        and (param or "").strip().replace("\\", "/").lower() == "tasks.md"
    )



def task_has_evidence(task_id: int, task_title: str) -> bool:
    """Deterministic evidence checks for tasks that can be completed safely."""
    title = (task_title or "").lower()

    if any(word in title for word in ("requirement", "requirements", "scope")):
        candidates = (
            "REQUIREMENTS.md",
            "requirements.md",
            "REQUIREMENTS.txt",
        )
        for filename in candidates:
            path = Path(root_path()) / filename
            if path.is_file() and path.stat().st_size > 50:
                return True

    if any(word in title for word in ("test", "testing", "verification", "verify")):
        # A passing pytest/compile result must be logged by the current step.
        return False

    return False


def root_path() -> str:
    return str(Path(__file__).resolve().parent)


def emergency_task_transition(task_id: int, task_title: str, last_action: str, last_result: str) -> str:
    """
    Final deterministic escape hatch.
    We never call the LLM recursively forever.
    """
    if task_has_evidence(task_id, task_title):
        return update_task(
            task_id,
            False,
            "Automatically completed after deterministic artifact evidence was found "
            "and the model repeatedly failed to advance the task.",
        )

    return update_task(
        task_id,
        True,
        "Skipped after recovery commands repeatedly failed to produce progress.",
    )


def recovery_prompt(task_id: int, task_title: str, last_action: str, last_result: str) -> str:
    return f"""
STALLED TASK RECOVERY

CURRENT TASK:
Adım {task_id}: {task_title}

LAST ACTION:
{last_action}

LAST RESULT:
{last_result[:1500]}

TASKS.md is already fully included in your context.

NEVER READ TASKS.md.
NEVER repeat the previous action without new evidence.

Choose exactly one new progress-making action:
SEARCH_CODE
SEARCH_WEB
READ a relevant source file
WRITE an application file
CMD
TEST
TASK_DONE when the task is actually complete

For a requirements/design task:
1. create the artifact once,
2. inspect the artifact,
3. mark TASK_DONE with evidence.
"""


def deterministic_escape(task_id, task_title, events):
    title = (task_title or "").lower()
    if "requirement" in title or "scope" in title:
        for name in ("REQUIREMENTS.md", "requirements.md", "REQUIREMENTS.txt"):
            path = Path(name)
            if path.is_file() and path.stat().st_size > 100:
                return mark_task(
                    task_id,
                    False,
                    "Completed automatically: required artifact exists after bounded recovery.",
                )
    return mark_task(
        task_id,
        True,
        "Skipped after bounded recovery failed to produce progress.",
    )


def summarize(goal: str, step: int, task_id: int, title: str, events: list[str]) -> str:
    prompt = (
        f"{SUMMARY_PROMPT}\n\n"
        f"GOAL:\n{goal}\n"
        f"STEP={step}\n"
        f"CURRENT TASK={task_id}: {title}\n"
        f"TASKS.MD:\n{read_tasks()}\n"
        f"RECENT EVENTS:\n" + "\n".join(events[-18:])
    )

    started = time.perf_counter()

    response = ask_agent(
        prompt,
        max_tokens=1500,
        ctx=min(CONTEXT_SIZE, 6144),
    )

    event("SUMMARY LATENCY", f"{time.perf_counter() - started:.2f}s")
    show("QWEN SUMMARY", response)
    log_summary(step, response)

    return response


# ------------------------------------------------------------
# Tool dispatch
# ------------------------------------------------------------

def dispatch(command: str, param: str, instruction: str, content: str, task_id: int) -> str:
    command = command.upper()
    event("DISPATCH", f"{command} param={param}")

    if command == "LIST":
        return list_dir()

    if command == "READ":
        return read_file(param)

    if command == "SEARCH_CODE":
        return search_code(param)

    if command == "SEARCH_WEB":
        return search_web(param)

    if command == "TEST":
        return verify_full_project()

    if command == "CMD":
        if not param:
            return "ERROR: CMD requires a command"
        return run_command(param)

    if command == "WRITE":
        if not content:
            return "ERROR: WRITE requires CONTENT."
        return write_file(param, content)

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
        if target is None:
            return "ERROR: no task id"
        return update_task(target, False, instruction)

    if command == "SKIP_TASK":
        target = int(param) if param.isdigit() else task_id
        if target is None:
            return "ERROR: no task id"
        return update_task(target, True, instruction)

    if command == "DONE":
        return "DONE"

    return f"ERROR: invalid command {command}"


# ------------------------------------------------------------
# Main loop
# ------------------------------------------------------------


def create_repair_plan(
    goal: str,
    task_id: int,
    task_title: str,
    failed_file: str,
    error_output: str,
    recent_events: list[str],
):
    prompt = f"""
{MASTER_AGENT_PROMPT}

REPAIR MODE — the runtime has detected a real verification failure.

USER GOAL:
{goal}

CURRENT TASK:
Adım {task_id}: {task_title}

FAILED FILE:
{failed_file}

ACTUAL ERROR:
{error_output}

RECENT EVENTS:
{chr(10).join(recent_events[-10:])}

First diagnose the actual error.
Then return:
Your repair must be verified with BOTH pytest and unittest before claiming success.

<REPAIR_PLAN>
1. ...
2. ...
</REPAIR_PLAN>
<COMMAND>READ|SEARCH_CODE|SEARCH_WEB|WRITE|CMD|TEST</COMMAND>
<PARAM>...</PARAM>
<INSTRUCTION>immediate repair action</INSTRUCTION>
<CONTENT>complete file contents only for WRITE</CONTENT>

Do not use TASK_DONE here.
Do not invent test results.
Fix the observed error and then verify it.
"""
    started = time.perf_counter()
    response = ask_agent(
        prompt,
        max_tokens=2600,
        ctx=CONTEXT_SIZE,
    )
    event("REPAIR PLAN LATENCY", f"{time.perf_counter() - started:.2f}s")
    show("QWEN REPAIR PLAN", response)
    return (
        tag(response, "REPAIR_PLAN"),
        tag(response, "COMMAND").upper(),
        tag(response, "PARAM"),
        tag(response, "INSTRUCTION"),
        tag(response, "CONTENT"),
    )


def repair_after_verify_failure(
    goal: str,
    task_id: int,
    task_title: str,
    failed_file: str,
    error_output: str,
    recent_events: list[str],
    max_repairs: int = 3,
) -> str:
    last_error = error_output

    for repair_no in range(1, max_repairs + 1):
        terminal_banner(f"REPAIR {repair_no}/{max_repairs}")

        plan, command, param, instruction, content = create_repair_plan(
            goal,
            task_id,
            task_title,
            failed_file,
            last_error,
            recent_events,
        )

        if plan:
            show("REPAIR PLAN", plan)

        if command not in {"READ", "SEARCH_CODE", "SEARCH_WEB", "WRITE", "CMD", "TEST"}:
            return f"ERROR: invalid repair command {command}"

        result = dispatch(
            command,
            param,
            instruction,
            content,
            task_id,
        )
        show("REPAIR ACTION RESULT", result)

        recent_events.append(
            f"REPAIR {repair_no}: {command} {param} -> {result[:1200]}"
        )

        if command == "WRITE":
            if "AUTO-VERIFY PASS" in result:
                event("REPAIR VERIFIED", failed_file)
                return result
            last_error = result
            continue

        if command in {"CMD", "TEST"}:
            if not result.startswith("ERROR"):
                return result
            last_error = result
            continue

        last_error = result

    return (
        f"ERROR: repair budget exhausted for {failed_file}\\n"
        f"{last_error[:3000]}"
    )


def run_agent() -> None:
    init_db()

    terminal_banner("LOCALFORGE — QWEN MASTER AGENT")
    print("MODEL:", MODEL, flush=True)
    print("PYTHON:", sys.executable, flush=True)

    terminal_banner("USER INPUT")
    goal = input("Görev:\n> ").strip()

    if not goal:
        return

    if len(goal) > 12000:
        goal = goal[:12000]
        event("INPUT", "truncated to 12000 characters")

    event("USER GOAL", goal)

    started = datetime.now()
    deadline = (
        None
        if AUTONOMOUS_HOURS <= 0
        else started + timedelta(hours=AUTONOMOUS_HOURS)
    )

    events: list[str] = []
    failure_counts: dict[str, int] = {}
    recent_actions: list[str] = []
    recovery_attempts: dict[int, int] = {}
    recovery_counts: dict[int, int] = {}

    last_action = ""
    last_result = ""
    state_summary = ""

    # --------------------------------------------------------
    # PHASE 1: PLAN FIRST
    # --------------------------------------------------------
    terminal_banner("PHASE 1/5 — TASKS.md PLAN")

    try:
        create_plan(goal)
    except Exception as exc:
        event("FATAL", str(exc))
        event("STOP", "No implementation was executed.")
        return

    # --------------------------------------------------------
    # PHASE 2: RAG
    # --------------------------------------------------------
    terminal_banner("PHASE 2/5 — RAG INDEX")

    try:
        status = index_project()
        event("RAG", status)
        events.append("RAG: " + status)
    except Exception as exc:
        event("RAG ERROR", str(exc))
        events.append(f"RAG ERROR: {exc}")

    # --------------------------------------------------------
    # PHASE 3: TASK LOOP
    # --------------------------------------------------------
    terminal_banner("PHASE 3/5 — TASK LOOP")

    step = 0
    while MAX_STEPS <= 0 or step < MAX_STEPS:
        step += 1
        if deadline is not None and datetime.now() >= deadline:
            event("DEADLINE", "autonomous time limit reached")
            events.append("Autonomous deadline reached.")
            break

        task_id, task_title = current_task()

        if task_id is None:
            event("TASKS", "all tasks complete")
            break

        set_current_task(task_id)

        terminal_banner(f"STEP {step} — TASK {task_id}")
        event("CURRENT TASK", f"Adım {task_id}: {task_title}")
        show_tasks()

        if step == 1 or step % SUMMARY_EVERY_STEPS == 0:
            state_summary = summarize(
                goal,
                step,
                task_id,
                task_title,
                events,
            )

        controller_prompt = f"""
{MASTER_AGENT_PROMPT}

The master plan already exists.
Do NOT create a new plan.

TASKS.md is authoritative.
NEVER use READ on TASKS.md; its full contents are already in this prompt.

USER GOAL:
{goal}

CURRENT TASK:
Adım {task_id}: {task_title}

TASKS.MD:
{read_tasks()}

STATE SUMMARY:
{state_summary}

LAST ACTION:
{last_action or "(none)"}

LAST RESULT:
{last_result[:1500] or "(none)"}

RECENT EVENTS:
{chr(10).join(events[-15:])}

Rules:
- Work ONLY on the current unchecked task.
- Do not jump ahead.
- Do not repeat the last action without new evidence.
- For requirements/design tasks, create the artifact once, inspect it, then TASK_DONE.
- Do not modify LocalForge infrastructure files.
- For WRITE: PARAM is filename, CONTENT is complete file content, INSTRUCTION is only a short description.
"""

        event("QWEN", "controller call")
        started_call = time.perf_counter()

        response = ask_agent(
            controller_prompt,
            max_tokens=3200,
            ctx=CONTEXT_SIZE,
        )

        event(
            "QWEN LATENCY",
            f"{time.perf_counter() - started_call:.2f}s",
        )
        show("QWEN CONTROLLER", response)

        state = tag(response, "STATE", "IMPLEMENT").upper()
        command = tag(response, "COMMAND").upper()
        param = tag(response, "PARAM")
        instruction = tag(response, "INSTRUCTION")
        content = tag(response, "CONTENT")

        print("\n----- QWEN DECISION -----", flush=True)
        print("STATE:", state, flush=True)
        print("COMMAND:", command, flush=True)
        print("PARAM:", param, flush=True)
        print("INSTRUCTION:", instruction, flush=True)
        if command == "WRITE":
            print("CONTENT LENGTH:", len(content), flush=True)
        print("-------------------------", flush=True)

        signature = action_signature(task_id, command, param)

        # ----------------------------------------------------
        # BOUNDED redundant-action guard
        # ----------------------------------------------------
        redundant = is_forbidden_action(command, param) or (
            recent_actions and recent_actions[-1] == signature
        )

        if redundant:
            terminal_banner("ANTI-LOOP RECOVERY")
            recovery_counts[task_id] = recovery_counts.get(task_id, 0) + 1
            event(
                "REDUNDANT ACTION",
                f"{command} {param} | recovery={recovery_counts[task_id]}/2",
            )

            # After two failed recovery attempts, stop asking the same
            # model the same question. Use deterministic evidence.
            if recovery_counts[task_id] >= 2:
                transition = emergency_task_transition(
                    task_id,
                    task_title,
                    last_action,
                    last_result,
                )
                event("EMERGENCY TASK TRANSITION", transition)
                result = transition
                command = "TASK_DONE" if transition.startswith("TASK") and " DONE" in transition else "SKIP_TASK"
                param = str(task_id)
                signature = action_signature(task_id, command, param)
            else:
                recovery_response = ask_agent(
                    controller_prompt
                    + "\n\n"
                    + recovery_prompt(
                        task_id,
                        task_title,
                        last_action,
                        last_result,
                    ),
                    max_tokens=2600,
                    ctx=CONTEXT_SIZE,
                )

                show("QWEN FORCED RECOVERY", recovery_response)

                recovered_state = tag(
                    recovery_response,
                    "STATE",
                    "INSPECT",
                ).upper()
                recovered_command = tag(
                    recovery_response,
                    "COMMAND",
                ).upper()
                recovered_param = tag(
                    recovery_response,
                    "PARAM",
                )
                recovered_instruction = tag(
                    recovery_response,
                    "INSTRUCTION",
                )
                recovered_content = tag(
                    recovery_response,
                    "CONTENT",
                )

                recovered_signature = action_signature(
                    task_id,
                    recovered_command,
                    recovered_param,
                )

                # Recovery MUST actually change the action.
                if (
                    is_forbidden_action(
                        recovered_command,
                        recovered_param,
                    )
                    or recovered_signature == signature
                ):
                    event(
                        "RECOVERY FAILED",
                        "Qwen returned the same/restricted action; "
                        "deterministic transition will be used next.",
                    )

                    transition = emergency_task_transition(
                        task_id,
                        task_title,
                        last_action,
                        last_result,
                    )
                    event(
                        "EMERGENCY TASK TRANSITION",
                        transition,
                    )

                    if transition.startswith("TASK"):
                        command = "TASK_DONE"
                    else:
                        command = "SKIP_TASK"

                    param = str(task_id)
                    instruction = transition
                    content = ""
                    result = transition
                    signature = action_signature(
                        task_id,
                        command,
                        param,
                    )
                else:
                    state = recovered_state
                    command = recovered_command
                    param = recovered_param
                    instruction = recovered_instruction
                    content = recovered_content
                    signature = recovered_signature

        if command == "DONE":
            remaining, _ = current_task()
            result = (
                "DONE"
                if remaining is None
                else f"ERROR: DONE rejected; task {remaining} remains open."
            )
        elif command == "TASK_DONE":
            evidence = (last_result or "").lower()
            if not (
                "auto-verify pass" in evidence
                or "passed" in evidence
                or "test passed" in evidence
                or "exit=0" in evidence
            ):
                result = (
                    "ERROR: TASK_DONE rejected. The immediately previous action "
                    "must contain successful AUTO-VERIFY/TEST/CMD evidence."
                )
            else:
                result = dispatch(
                    command,
                    param,
                    instruction,
                    content,
                    task_id,
                )
        else:
            result = dispatch(
                command,
                param,
                instruction,
                content,
                task_id,
            )

        recent_actions.append(signature)
        if len(recent_actions) > 25:
            recent_actions = recent_actions[-25:]

        last_action = f"{command} {param}".strip()
        last_result = str(result)

        show("TOOL RESULT", result)

        if (
            command in {"WRITE", "CMD", "TEST"}
            and str(result).startswith(("ERROR:", "SUCCESS:"))
            and (
                "AUTO-VERIFY" in str(result)
                and "failed" in str(result)
                or "PYTEST" in str(result)
                or "UNITTEST" in str(result)
                or "Traceback" in str(result)
                or "FAILED" in str(result)
            )
        ):
            result = repair_after_verify_failure(
                goal,
                task_id,
                task_title,
                param,
                result,
                events,
                max_repairs=3,
            )
            last_result = str(result)
            show("REPAIR FINAL RESULT", result)
            events.append(
                f"REPAIR FINAL: task={task_id} file={param} result={result[:1200]}"
            )

        elif (
            command in {"CMD", "TEST"}
            and str(result).startswith("ERROR:")
            and ("Traceback" in str(result) or "SyntaxError" in str(result))
        ):
            result = repair_after_verify_failure(
                goal,
                task_id,
                task_title,
                param,
                result,
                events,
                max_repairs=3,
            )
            last_result = str(result)
            show("REPAIR FINAL RESULT", result)
            events.append(
                f"REPAIR FINAL: task={task_id} command={command} result={result[:1200]}"
            )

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

        # ----------------------------------------------------
        # Failure counter
        # ----------------------------------------------------
        key = f"{task_id}:{command}:{param}".lower()

        failed = (
            result.startswith("ERROR")
            or result.startswith("[ERROR")
            or "CONNECTION ERROR" in result
        )

        if failed:
            failure_counts[key] = failure_counts.get(key, 0) + 1

            event(
                "FAILURE COUNT",
                f"{key} = {failure_counts[key]}/{MAX_SAME_FAILURES}",
            )

            if failure_counts[key] >= MAX_SAME_FAILURES:
                skip_result = update_task(
                    task_id,
                    True,
                    (
                        f"Rabbit-hole prevention after "
                        f"{MAX_SAME_FAILURES} repeated failures."
                    ),
                )

                event("RABBIT-HOLE", skip_result)
                event("OLLAMA FLUSH", unload_agent())
                failure_counts.pop(key, None)

        else:
            failure_counts.pop(key, None)

        # ----------------------------------------------------
        # Task completed
        # ----------------------------------------------------
        if command == "TASK_DONE" and result.startswith("TASK"):
            terminal_banner(
                f"TASK {task_id} COMPLETED"
            )

            next_id, _ = current_task()
            set_current_task(next_id)

            event(
                "NEXT TASK",
                str(next_id) if next_id is not None else "NONE",
            )

            show_tasks()

            try:
                refresh = index_project()
                event("RAG REFRESH", refresh)
                events.append(
                    "RAG REFRESH: " + refresh
                )
            except Exception as exc:
                event(
                    "RAG REFRESH ERROR",
                    str(exc),
                )
                events.append(
                    f"RAG REFRESH ERROR: {exc}"
                )

            event("OLLAMA FLUSH", unload_agent())

    # --------------------------------------------------------
    # PHASE 4: FINAL COMPILE
    # --------------------------------------------------------
    terminal_banner("PHASE 4/5 — FINAL COMPILE")

    final_compile = run_command(
        "python -m compileall -q ."
    )
    show("FINAL COMPILE", final_compile)
    events.append(
        "FINAL COMPILE: " + final_compile
    )

    # --------------------------------------------------------
    # PHASE 5: REPORT
    # --------------------------------------------------------
    terminal_banner("PHASE 5/5 — FINAL REPORT")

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

    report_result = write_file(
        "FINAL_REPORT.md",
        report,
    )

    show(
        "FINAL REPORT WRITE",
        report_result,
    )

    event("FINAL UNLOAD", unload_agent())
    terminal_banner("LOCALFORGE FINISHED")


if __name__ == "__main__":
    run_agent()
