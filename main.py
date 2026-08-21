from __future__ import annotations

import re
from datetime import datetime, timedelta
from pathlib import Path

from bootstrap import ensure_dependencies

if not ensure_dependencies():
    raise SystemExit('Dependency installation failed.')

from config import MODEL, TASKS_FILE, AUTONOMOUS_HOURS, MAX_STEPS, MAX_SAME_FAILURES, SUMMARY_EVERY_STEPS
from db_manager import init_db, log_step, log_task_event, log_summary, search_memory, learn_new, completed_tasks, installs
from llm_service import ask_agent, unload_agent
from tools import list_dir, read_file, write_file, delete_file, run_command, rollback_action, search_web, search_code, index_project, hardware_status

MASTER = '''You are LocalForge, a fully autonomous software engineering master agent. You are the only model and you act as architect, planner, coder, debugger, tester and reviewer.

LOOP: UNDERSTAND -> INSPECT -> PLAN -> SEARCH -> IMPLEMENT -> TEST -> ANALYZE -> FIX -> REVIEW -> DONE.

You may create and modify multiple files. Tests are part of implementation. Never claim success without verification. Use SEARCH_CODE before broad file reads. Use SEARCH_WEB when external documentation is uncertain. Use CMD for tests and pip installs; pip installs run in the project's venv. For complex work maintain TASKS.md. After 5 consecutive failures on the same operation/path, SKIP_TASK and move on.

Commands: LIST, READ, SEARCH_CODE, SEARCH_WEB, CMD, TEST, WRITE, DELETE, SEARCH_MEMORY, LEARN, ROLLBACK, TASK_DONE, SKIP_TASK, STATUS, DONE.

Return ONLY:
<STATE>UNDERSTAND|PLAN|IMPLEMENT|TEST|FIX|REVIEW|DONE|SKIP</STATE>
<LOGIC>...</LOGIC>
<COMMAND>...</COMMAND>
<PARAM>...</PARAM>
<INSTRUCTION>...</INSTRUCTION>
'''

def tag(text,name,default=''):
    m=re.search(rf'<{name}>(.*?)</{name}>',text or '',re.DOTALL|re.I)
    return m.group(1).strip() if m else default

def tasks():
    try:return Path(TASKS_FILE).read_text(encoding='utf-8')
    except Exception:return ''

def current_task():
    for line in tasks().splitlines():
        m=re.match(r'^- \[ \] Adım (\d+):\s*(.+)$',line.strip())
        if m:return int(m.group(1)),m.group(2)
    return None,None

def update_task(task_id,skipped=False,detail=''):
    text=tasks(); patt=re.compile(rf'^- \[[ xX]\] Adım {task_id}:\s*(.+)$'); out=[];found=False
    for line in text.splitlines():
        m=patt.match(line.strip())
        if m:
            out.append(f"- [X] Adım {task_id}: {m.group(1)}{' [SKIPPED]' if skipped else ''}");found=True
        else:out.append(line)
    if not found:return 'ERROR: task not found'
    write_file('TASKS.md','\n'.join(out)+'\n'); status='SKIPPED' if skipped else 'DONE';log_task_event(task_id,status,detail);return f'TASK {task_id} {status}'

def dispatch(command,param,instruction,task_id):
    c=command.upper()
    if c=='LIST':return list_dir()
    if c=='READ':return read_file(param)
    if c=='SEARCH_CODE':return search_code(param)
    if c=='SEARCH_WEB':return search_web(param)
    if c in {'CMD','TEST'}:return run_command(param or 'python -m pytest -q')
    if c=='WRITE':return write_file(param,instruction)
    if c=='DELETE':return delete_file(param)
    if c=='SEARCH_MEMORY':return search_memory(param)
    if c=='LEARN':return learn_new(param,instruction)
    if c=='ROLLBACK':return rollback_action()
    if c=='TASK_DONE':return update_task(int(param) if param.isdigit() else task_id,False,instruction)
    if c=='SKIP_TASK':return update_task(int(param) if param.isdigit() else task_id,True,instruction)
    if c=='STATUS':return hardware_status()
    if c=='DONE':return 'DONE'
    return f'ERROR: invalid command {c}'

def run_agent():
    init_db();print('='*78);print('LOCALFORGE — QWEN MASTER AGENT');print('MODEL:',MODEL);print('='*78)
    goal=input('Görev:\n> ').strip()
    if not goal:return
    started=datetime.now();deadline=started+timedelta(hours=AUTONOMOUS_HOURS);events=[];failure_counts={};state=''
    try:
        r=index_project();print('[RAG]',r);events.append(r)
    except Exception as e:events.append(f'RAG ERROR: {e}')

    for step in range(1,MAX_STEPS+1):
        if datetime.now()>=deadline:events.append('TIME LIMIT');break
        task_id,title=current_task()
        if step==1:
            prompt=f"{MASTER}\nUSER GOAL:\n{goal}\nDecide whether this needs TASKS.md. If complex, create 10-15 tasks now with WRITE TASKS.md. If simple, immediately implement with WRITE and TEST."
        else:
            prompt=f"{MASTER}\nUSER GOAL:\n{goal}\nMODE={'COMPLEX' if task_id else 'SIMPLE'}\nTASKS.MD:\n{tasks() or '(none)'}\nCURRENT TASK:{task_id} {title}\nRECENT EVENTS:\n"+'\n'.join(events[-12:])
        if step%SUMMARY_EVERY_STEPS==0 or step==2:
            s=ask_agent(f'Summarize durable state for this task.\nGOAL:{goal}\nTASKS:{tasks()}\nEVENTS:{chr(10).join(events[-20:])}',1200);log_summary(step,s);state=s
            prompt+=f"\nSTATE SUMMARY:\n{state}"
        response=ask_agent(prompt,3500);command=tag(response,'COMMAND').upper();param=tag(response,'PARAM');instruction=tag(response,'INSTRUCTION')
        result=dispatch(command,param,instruction,task_id)
        log_step(step,f'{command} {param}',result);events.append(f'STEP {step}: {command} -> {result[:1000]}')
        if command=='DONE':break
        key=f'{task_id}:{command}:{param}'.lower();failed=result.startswith(('ERROR','[ERROR')) or 'CONNECTION ERROR' in result
        if failed:
            failure_counts[key]=failure_counts.get(key,0)+1
            if failure_counts[key]>=MAX_SAME_FAILURES and task_id is not None:
                events.append(update_task(task_id,True,'Rabbit-hole prevention after 5 repeated failures.'));failure_counts.pop(key,None)
        else:failure_counts.pop(key,None)
    report=f'''# LocalForge Final Report\n\nGenerated: {datetime.now().isoformat(timespec="seconds")}\nModel: {MODEL}\n\n## Goal\n{goal}\n\n## TASKS.md\n{tasks()}\n\n## Task events\n{completed_tasks()}\n\n## Installed packages\n{installs()}\n\n## Events\n{chr(10).join(events[-100:])}\n'''
    write_file('FINAL_REPORT.md',report);print('[UNLOAD]',unload_agent())

if __name__=='__main__':run_agent()
