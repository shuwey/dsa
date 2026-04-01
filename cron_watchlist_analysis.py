#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
每天定时分析自选股并发送报告
Cron: 0 2 * * 1-5  cd /root/.openclaw/workspace-feishu/dsa && python3 cron_watchlist_analysis.py
"""
import os, sys, time, json, sqlite3, subprocess
from datetime import datetime, date
from pathlib import Path

DSA_DIR = '/root/.openclaw/workspace-feishu/dsa'
DB_PATH = f'{DSA_DIR}/data/stock_analysis.db'
REPORTS_DIR = f'{DSA_DIR}/reports'
API_BASE = 'http://localhost:8000/api/v1/analysis'
LOG_FILE = f'{DSA_DIR}/logs/cron_watchlist.log'
MAX_WAIT = 1800
POLL = 30

def log(msg):
    ts = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    line = f"[{ts}] {msg}"
    print(line)
    with open(LOG_FILE, 'a') as f:
        f.write(line + '\n')

def get_watchlist_codes():
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute('SELECT DISTINCT code FROM watchlist')
    codes = [r[0] for r in cur.fetchall()]
    if not codes:
        cur.execute('''SELECT DISTINCT code FROM analysis_history 
                       WHERE operation_advice IN ("买入","强势","关注") 
                       AND created_at > date("now","-30 days")''')
        codes = [r[0] for r in cur.fetchall()]
    conn.close()
    log(f"自选股数量: {len(codes)}")
    return codes

def is_api_running():
    try:
        import requests
        r = requests.get('http://localhost:8000/api/health', timeout=3)
        return r.status_code == 200
    except:
        return False

def start_api():
    log("启动API...")
    env = os.environ.copy()
    env_file = f'{DSA_DIR}/.env'
    if os.path.exists(env_file):
        with open(env_file) as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith('#') and '=' in line:
                    k, v = line.split('=', 1)
                    env[k.strip()] = v.strip()
    cmd = ['python3', '-c', f'''
import uvicorn, os
os.chdir("{DSA_DIR}")
os.environ["PYTHONPATH"] = "{DSA_DIR}"
from api.app import app
uvicorn.run(app, host="0.0.0.0", port=8000, log_level="error")
''']
    proc = subprocess.Popen(cmd, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    log(f"API PID: {proc.pid}")
    for i in range(30):
        time.sleep(2)
        if is_api_running():
            log("API就绪")
            return proc
    log("API启动失败")
    return None

def submit_analysis(codes):
    import requests
    log(f"提交分析: {len(codes)} 只")
    try:
        r = requests.post(f'{API_BASE}/analyze',
            json={'stock_codes': codes, 'selection_source': 'import'},
            timeout=30)
        if r.status_code == 202:
            data = r.json()
            # 批量响应：task_id 在 items[0]；单任务响应：task_id 在顶层
            tid = data.get('task_id')
            if not tid and data.get('items'):
                tid = data['items'][0].get('task_id')
            if not tid:
                tid = data.get('query_id')
            log(f"task_id: {tid}")
            return tid
        # 重复任务：返回 409，提取 existing_task_id 继续等待
        if r.status_code == 409:
            data = r.json()
            tid = data.get('existing_task_id')
            log(f"任务已在队列中: {tid}")
            return tid
        log(f"提交失败: {r.status_code} {r.text}")
    except Exception as e:
        log(f"提交异常: {e}")
    return None

def wait_task(tid):
    import requests
    log(f"等待完成: {tid}")
    start = time.time()
    while time.time() - start < MAX_WAIT:
        try:
            r = requests.get(f'{API_BASE}/status/{tid}', timeout=10)
            if r.status_code == 200:
                status = r.json().get('status', '')
                if status == 'completed':
                    log("分析完成!")
                    return True
                elif status == 'failed':
                    log(f"失败: {r.json().get('error')}")
                    return False
            time.sleep(POLL)
        except Exception as e:
            log(f"查询异常: {e}")
            time.sleep(POLL)
    log("等待超时")
    return False

def send_feishu(content: str) -> bool:
    """通过飞书SDK发送消息"""
    sys.path.insert(0, DSA_DIR)
    try:
        from send_feishu import send_text
        # 飞书消息限制，约18000字符
        max_len = 18000
        if len(content) <= max_len:
            return send_text(content)
        else:
            # 分段发送
            parts = []
            for i in range(0, len(content), max_len):
                parts.append(content[i:i+max_len])
            log(f"拆分为{len(parts)}段发送")
            for j, part in enumerate(parts):
                header = f"📊 自选股分析 Part {j+1}/{len(parts)}\n\n"
                if not send_text(header + part):
                    return False
            return True
    except Exception as e:
        log(f"发送失败: {e}")
        return False

def main():
    log("=" * 50)
    log("定时自选股分析开始")
    today_str = date.today().strftime('%Y%m%d')
    
    # 1. 启动/检查API
    api_proc = None
    if not is_api_running():
        api_proc = start_api()
        if not api_proc:
            log("API无法启动")
            sys.exit(1)
    else:
        log("API已在运行")
    
    try:
        # 2. 获取自选股
        codes = get_watchlist_codes()
        if not codes:
            log("无自选股")
            return
        
        # 3. 提交分析
        tid = submit_analysis(codes)
        if not tid:
            log("提交失败")
            sys.exit(1)
        
        # 4. 等待完成
        wait_task(tid)
        
        # 5. 读取报告并发送
        report_file = f'{REPORTS_DIR}/report_{today_str}.md'
        if not os.path.exists(report_file):
            reports = sorted(Path(REPORTS_DIR).glob('report_*.md'), key=lambda p: p.stat().st_mtime)
            if reports:
                report_file = str(reports[-1])
                log(f"使用报告: {report_file}")
        
        if os.path.exists(report_file):
            with open(report_file, 'r', encoding='utf-8') as f:
                content = f.read()
            log(f"报告长度: {len(content)} 字符")
            send_feishu(content)
            log("发送完成!")
        else:
            log(f"报告不存在: {report_file}")
        
    finally:
        if api_proc:
            subprocess.run('pkill -f "uvicorn.*8000"', shell=True, stderr=subprocess.DEVNULL)
    
    log("=" * 50)

if __name__ == '__main__':
    main()
