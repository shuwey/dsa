#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
批量重跑失败股票分析 - 使用任务API精确追踪，发现失败即停
"""
import requests
import time
import json
import sqlite3
import sys

API_ANALYZE = "http://localhost:8000/api/v1/analysis/analyze"
API_STATUS = "http://localhost:8000/api/v1/analysis/status"
LOG_FILE = "/tmp/batch_rerun.log"

def log(msg):
    print(msg, flush=True)
    with open(LOG_FILE, "a") as f:
        f.write(msg + "\n")
        f.flush()

def get_task_status(task_id):
    """查询任务状态"""
    try:
        resp = requests.get(f"{API_STATUS}/{task_id}", timeout=10)
        if resp.status_code == 200:
            return resp.json()
    except:
        pass
    return None

def wait_for_task(task_id, code, timeout=300):
    """等待任务完成，返回 (成功否, 消息)"""
    for attempt in range(timeout // 5):
        time.sleep(5)
        
        task = get_task_status(task_id)
        if task and task.get('status') == 'completed':
            # Task completed, check DB for result
            conn = sqlite3.connect('/root/.openclaw/workspace-feishu/dsa/data/stock_analysis.db')
            cur = conn.cursor()
            cur.execute('''
                SELECT id, sentiment_score, analysis_summary, raw_result
                FROM analysis_history 
                WHERE code = ?
                ORDER BY id DESC LIMIT 1
            ''', (code,))
            row = cur.fetchone()
            conn.close()
            
            if row:
                summary = row[2] if row[2] else ""
                raw = json.loads(row[3]) if row[3] else {}
                
                if summary and summary != "待补充" and summary.strip():
                    return True, f"成功: {summary[:50]}..."
                
                if raw.get('success') == False:
                    error = raw.get('error_message', 'unknown')
                    return False, f"LLM失败: {str(error)[:100]}"
            
            return False, "任务完成但无有效结果"
        
        if task and task.get('status') == 'failed':
            return False, f"任务失败: {task.get('error', 'unknown')}"
    
    return False, "等待超时"

def get_failed_stocks():
    """获取需要重跑的股票"""
    conn = sqlite3.connect('/root/.openclaw/workspace-feishu/dsa/data/stock_analysis.db')
    cur = conn.cursor()
    cur.execute('SELECT DISTINCT code, name FROM analysis_history ORDER BY code')
    all_codes = {row[0]: row[1] for row in cur.fetchall()}
    conn.close()
    
    failed = []
    for code, name in all_codes.items():
        conn = sqlite3.connect('/root/.openclaw/workspace-feishu/dsa/data/stock_analysis.db')
        cur = conn.cursor()
        cur.execute('''
            SELECT analysis_summary, raw_result
            FROM analysis_history 
            WHERE code = ?
            ORDER BY id DESC LIMIT 1
        ''', (code,))
        row = cur.fetchone()
        conn.close()
        
        if not row:
            failed.append((code, name))
            continue
        
        summary = row[0] if row[0] else ""
        raw = json.loads(row[1]) if row[1] else {}
        
        if raw.get('success') == False:
            failed.append((code, name))
        elif not summary or summary == "待补充":
            failed.append((code, name))
    
    return failed

def main():
    with open(LOG_FILE, "w") as f:
        f.write("")
    
    print("正在扫描需要重跑的股票...")
    codes = get_failed_stocks()
    total = len(codes)
    log(f"需要重跑: {total} 只")
    print(f"需要重跑: {total} 只 (失败即停模式)")
    
    if total == 0:
        print("没有需要重跑的股票！")
        return
    
    success_count = 0
    fail_count = 0
    
    for i, (code, name) in enumerate(codes):
        print(f"[{i+1}/{total}] {code} {name}...", end=" ", flush=True)
        log(f"[{i+1}/{total}] 分析 {code} {name}...")
        
        try:
            resp = requests.post(API_ANALYZE, json={
                "stock_code": code,
                "selection_source": "manual"
            }, timeout=30)
            
            if resp.status_code == 409:
                # Already running
                print(f"⚡ 任务已在队列中，跳过")
                log(f"  跳过: 任务已在队列中")
                success_count += 1
                continue
            elif resp.status_code not in (200, 202):
                print(f"✗ 提交失败 HTTP {resp.status_code}")
                log(f"!!! 提交失败 HTTP {resp.status_code}: {resp.text[:100]}")
                fail_count += 1
                break
            
            data = resp.json()
            task_id = data.get('task_id')
            
            if not task_id:
                print(f"✗ 无task_id")
                log(f"!!! 无task_id: {resp.text[:100]}")
                fail_count += 1
                break
            
        except Exception as e:
            print(f"✗ 提交异常: {e}")
            log(f"!!! 提交异常: {e}")
            fail_count += 1
            break
        
        ok, msg = wait_for_task(task_id, code)
        
        if ok:
            success_count += 1
            print(f"✓ {msg}")
        else:
            fail_count += 1
            print(f"\n!!! 分析失败停止 !!!")
            print(f"失败股票: {code} {name}")
            print(f"原因: {msg}")
            print(f"已成功: {success_count}/{i+1}")
            log(f"!!! 失败停止: {code} {name} - {msg}")
            break
        
        time.sleep(2)
    
    if fail_count == 0:
        log(f"=== 全部完成 {success_count} 只 ===")
        print(f"\n=== 全部完成！成功 {success_count} 只 ===")

if __name__ == "__main__":
    main()
