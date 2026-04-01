#!/usr/bin/env python3
"""飞书消息发送模块"""
import json
from lark_oapi import Client

APP_ID = 'cli_a94e062c8fb85cc1'
APP_SECRET = 'ErW4ysK44o0n6eXnZfMAGeYKpj5SIipb'
USER_ID = 'ou_250ac147cbb875707dc835afae39b76e'

_client = None

def get_client() -> Client:
    global _client
    if _client is None:
        _client = Client.builder()\
            .app_id(APP_ID)\
            .app_secret(APP_SECRET)\
            .build()
    return _client

def send_text(content: str) -> bool:
    """发送文本消息"""
    from lark_oapi.api.im.v1 import CreateMessageRequest
    from lark_oapi.api.im.v1.model.create_message_request_body import CreateMessageRequestBody
    
    # 正确构建JSON内容
    content_obj = {"text": content}
    content_str = json.dumps(content_obj, ensure_ascii=False)
    
    body = CreateMessageRequestBody.builder()\
        .receive_id(USER_ID)\
        .msg_type("text")\
        .content(content_str)\
        .build()
    
    req = CreateMessageRequest.builder()\
        .receive_id_type("open_id")\
        .request_body(body)\
        .build()
    
    resp = get_client().im.v1.message.create(req)
    if resp.code != 0:
        print(f"发送失败: {resp.msg}")
        return False
    return True

if __name__ == '__main__':
    import sys
    msg = sys.argv[1] if len(sys.argv) > 1 else "测试消息"
    ok = send_text(msg)
    print("发送成功!" if ok else "发送失败")
