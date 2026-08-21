from __future__ import annotations
import sqlite3
from datetime import datetime
from config import DB_NAME

def connect():
    c=sqlite3.connect(DB_NAME,timeout=30); c.execute('PRAGMA journal_mode=WAL'); return c

def init_db():
    c=connect(); cur=c.cursor()
    cur.execute('CREATE TABLE IF NOT EXISTS logs(id INTEGER PRIMARY KEY AUTOINCREMENT,timestamp TEXT,step INTEGER,action TEXT,result TEXT)')
    cur.execute('CREATE TABLE IF NOT EXISTS task_events(id INTEGER PRIMARY KEY AUTOINCREMENT,timestamp TEXT,task_id INTEGER,status TEXT,detail TEXT)')
    cur.execute('CREATE TABLE IF NOT EXISTS lessons(id INTEGER PRIMARY KEY AUTOINCREMENT,topic TEXT,lesson TEXT,created_at TEXT)')
    cur.execute('CREATE TABLE IF NOT EXISTS summaries(id INTEGER PRIMARY KEY AUTOINCREMENT,timestamp TEXT,step INTEGER,summary TEXT)')
    cur.execute('CREATE TABLE IF NOT EXISTS package_installs(id INTEGER PRIMARY KEY AUTOINCREMENT,timestamp TEXT,command TEXT,result TEXT)')
    cur.execute('CREATE TABLE IF NOT EXISTS file_cache(filename TEXT PRIMARY KEY,file_hash TEXT,content TEXT)')
    c.commit(); c.close()

def log_step(step,action,result):
    c=connect(); c.execute('INSERT INTO logs(timestamp,step,action,result) VALUES(?,?,?,?)',(datetime.now().isoformat(timespec='seconds'),step,action,result)); c.commit(); c.close()

def log_task_event(task_id,status,detail=''):
    c=connect(); c.execute('INSERT INTO task_events(timestamp,task_id,status,detail) VALUES(?,?,?,?)',(datetime.now().isoformat(timespec='seconds'),task_id,status,detail)); c.commit(); c.close()

def log_summary(step,summary):
    c=connect(); c.execute('INSERT INTO summaries(timestamp,step,summary) VALUES(?,?,?)',(datetime.now().isoformat(timespec='seconds'),step,summary)); c.commit(); c.close()

def learn_new(topic,lesson):
    c=connect(); c.execute('INSERT INTO lessons(topic,lesson,created_at) VALUES(?,?,?)',(topic,lesson,datetime.now().isoformat(timespec='seconds'))); c.commit(); c.close(); return 'Memory saved.'

def search_memory(keyword):
    c=connect(); rows=c.execute('SELECT topic,lesson FROM lessons WHERE topic LIKE ? OR lesson LIKE ? ORDER BY id DESC LIMIT 10',(f'%{keyword}%',f'%{keyword}%')).fetchall(); c.close(); return '\n'.join(f'- {a}: {b}' for a,b in rows) if rows else 'No memory found.'

def get_cache(name,h):
    c=connect(); row=c.execute('SELECT content FROM file_cache WHERE filename=? AND file_hash=?',(name,h)).fetchone(); c.close(); return row[0] if row else None

def set_cache(name,h,content):
    c=connect(); c.execute('REPLACE INTO file_cache(filename,file_hash,content) VALUES(?,?,?)',(name,h,content)); c.commit(); c.close()

def installs():
    c=connect(); rows=c.execute('SELECT timestamp,command,result FROM package_installs ORDER BY id').fetchall(); c.close(); return rows


def log_package_install(command, result):
    c=connect(); c.execute("INSERT INTO package_installs(timestamp,command,result) VALUES(?,?,?)",(datetime.now().isoformat(timespec="seconds"),command,result)); c.commit(); c.close()


def completed_tasks():
    c=connect(); rows=c.execute("SELECT task_id,status,detail FROM task_events ORDER BY id").fetchall(); c.close(); return rows
