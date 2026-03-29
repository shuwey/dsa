#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
批量提交上证股票分析任务
"""
import requests
import time
import sys
import os

API_BASE = "http://localhost:8000/api/v1/analysis/analyze"
BATCH_SIZE = 5
DELAY_BETWEEN_BATCHES = 3  # seconds
LOG_FILE = "/tmp/batch_run.log"

def log(msg):
    print(msg, flush=True)
    with open(LOG_FILE, "a") as f:
        f.write(msg + "\n")
        f.flush()

def load_missing_codes(path):
    with open(path) as f:
        return [line.strip() for line in f if line.strip()]

def submit_batch(codes):
    resp = requests.post(API_BASE, json={
        "stock_codes": codes,
        "selection_source": "import"
    }, timeout=60)
    return resp.status_code, resp.json() if resp.ok else resp.text

def main():
    # Clear log
    with open(LOG_FILE, "w") as f:
        f.write("")
    
    codes = load_missing_codes('/tmp/missing_stocks.txt')
    total = len(codes)
    log(f"开始批量提交 {total} 只股票 (批次大小={BATCH_SIZE})...")
    
    processed = 0
    batch_num = 0
    
    while processed < total:
        batch = codes[processed:processed + BATCH_SIZE]
        if not batch:
            break
        
        batch_num += 1
        status, data = submit_batch(batch)
        
        if status == 202:
            accepted = data.get('accepted_count', len(batch))
            log(f"批次{batch_num}: 成功提交 {accepted} 只 (累计 {processed + accepted}/{total})")
        else:
            log(f"批次{batch_num}: 失败 ({status}) - {str(data)[:100]}")
        
        processed += len(batch)
        
        if processed < total:
            time.sleep(DELAY_BETWEEN_BATCHES)
    
    log(f"=== 全部完成 {total} 只 ===")

if __name__ == "__main__":
    main()
