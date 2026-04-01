#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
重试失败的分析任务
自动分批提交，跟踪进度
"""
import json
import time
import sys
import requests
from datetime import datetime

API_BASE = 'http://localhost:8000/api/v1/analysis'
BATCH_SIZE = 10
CHECK_INTERVAL = 120  # 每2分钟检查进度
MAX_WAIT_PER_BATCH = 600  # 每批最多等10分钟

def load_codes():
    with open('/tmp/retry_codes.json') as f:
        data = json.load(f)
    return data['codes']

def check_api_health():
    try:
        r = requests.get('http://localhost:8000/', timeout=5)
        return r.status_code == 200
    except:
        return False

def submit_batch(codes: list, source: str = 'retry_batch') -> list:
    """提交一批，返回task_id列表"""
    task_ids = []
    try:
        r = requests.post(
            f'{API_BASE}/analyze',
            json={'stock_codes': codes, 'selection_source': source},
            timeout=30
        )
        if r.status_code == 202:
            data = r.json()
            items = data.get('items', [])
            for item in items:
                task_ids.append(item.get('task_id') or item.get('query_id'))
        else:
            print(f"  提交失败: {r.status_code} {r.text[:100]}")
    except Exception as e:
        print(f"  提交异常: {e}")
    return task_ids

def check_batch_status(task_ids: list) -> dict:
    """检查一批任务的状态"""
    completed = failed = pending = 0
    for tid in task_ids:
        if not tid:
            pending += 1
            continue
        try:
            r = requests.get(f'{API_BASE}/status/{tid}', timeout=10)
            if r.status_code == 200:
                status = r.json().get('status', '')
                if status == 'completed':
                    completed += 1
                elif status == 'failed':
                    failed += 1
                else:
                    pending += 1
        except:
            pending += 1
    return {'completed': completed, 'failed': failed, 'pending': pending}

def wait_for_batch(task_ids: list, batch_num: int, total_batches: int):
    """等待一批完成"""
    start = time.time()
    last_status = None
    while time.time() - start < MAX_WAIT_PER_BATCH:
        status = check_batch_status(task_ids)
        total = status['completed'] + status['failed'] + status['pending']
        if total == 0:
            # 检查API是否可用
            if check_api_health():
                time.sleep(10)
                continue
            else:
                print(f"\n  API不可用，等待恢复...")
                time.sleep(30)
                continue
        
        if status != last_status:
            print(f"\r  Batch {batch_num}/{total_batches}: 完成={status['completed']} 失败={status['failed']} 等待={status['pending']}", end='', flush=True)
            last_status = status
        
        if status['pending'] == 0:
            elapsed = time.time() - start
            print(f"\n  Batch {batch_num} 完成! 耗时{elapsed:.0f}秒")
            return
        
        time.sleep(CHECK_INTERVAL)
    
    print(f"\n  Batch {batch_num} 等待超时")

def main():
    codes = load_codes()
    total = len(codes)
    total_batches = (total + BATCH_SIZE - 1) // BATCH_SIZE
    
    print(f"{'='*50}")
    print(f"失败任务重试工具")
    print(f"{'='*50}")
    print(f"待重试总数: {total} 只")
    print(f"每批大小: {BATCH_SIZE}")
    print(f"总批数: {total_batches}")
    print(f"")
    
    # 检查API
    if not check_api_health():
        print("❌ API服务不可用，请先启动API服务器")
        print("   cd /root/.openclaw/workspace-feishu/dsa && python3 -m uvicorn api.app:app --host 0.0.0.0 --port 8000 &")
        sys.exit(1)
    
    print("✅ API服务正常")
    print("")
    
    # 分批提交
    for i in range(0, total, BATCH_SIZE):
        batch_num = i // BATCH_SIZE + 1
        batch_codes = codes[i:i+BATCH_SIZE]
        
        print(f"\n{'='*40}")
        print(f"提交 Batch {batch_num}/{total_batches} ({len(batch_codes)}只)")
        print(f"{'='*40}")
        
        task_ids = submit_batch(batch_codes)
        if not task_ids:
            print("  提交失败，跳过")
            continue
        
        print(f"  提交成功，等待完成...")
        wait_for_batch(task_ids, batch_num, total_batches)
    
    print(f"\n{'='*50}")
    print(f"全部提交完成!")
    print(f"{'='*50}")

if __name__ == '__main__':
    main()
