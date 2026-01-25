# lianghua/v6_agent/server/mcp_server.py
import json
import os
import sys
import pandas as pd
from http.server import HTTPServer, SimpleHTTPRequestHandler
import urllib.parse
import cgi
import time

# 导入引擎和建模器
sys.path.append(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "engine"))
sys.path.append(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "skills"))
from research_manager_v6 import ResearchManagerV6
from blueprint_parser import BlueprintParser

V6_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROPOSAL_FILE = os.path.join(V6_DIR, "server", "proposal.json")

class V6UnifiedHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=V6_DIR, **kwargs)

    def end_headers(self):
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', '*')
        self.send_header('Access-Control-Allow-Headers', '*')
        super().end_headers()

    def do_OPTIONS(self):
        self.send_response(200); self.end_headers()

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path == '/proposal':
            if os.path.exists(PROPOSAL_FILE):
                with open(PROPOSAL_FILE, 'r', encoding='utf-8') as f: data = f.read()
                self.send_response(200); self.send_header('Content-type', 'application/json'); self.end_headers()
                self.wfile.write(data.encode()); os.remove(PROPOSAL_FILE)
            else:
                self.send_response(404); self.end_headers()
        
        elif parsed.path == '/task':
            # 核心：收到灵感立即建模，不再依赖外部进程
            query = urllib.parse.parse_qs(parsed.query)
            insp = query.get('inspiration', [''])[0]
            freq = query.get('freq', ['day'])[0]
            print(f"📥 实时建模中: {insp}")
            
            parser = BlueprintParser()
            protocol = parser.generate_protocol(f"AUTO_{int(time.time())}", f"实验: {insp[:10]}", insp, f"网页即时灵感: {insp}")
            protocol["engine_config"]["frequency"] = freq
            
            with open(PROPOSAL_FILE, 'w', encoding='utf-8') as f:
                json.dump(protocol, f, ensure_ascii=False, indent=2)
            
            self.send_response(200); self.end_headers()
        else:
            super().do_GET()

    def do_POST(self):
        if self.path == '/run':
            form = cgi.FieldStorage(fp=self.rfile, headers=self.headers, environ={'REQUEST_METHOD': 'POST'})
            protocol_str = form.getvalue("protocol")
            if protocol_str:
                data = json.loads(protocol_str)
                print(f"🚀 即时回测启动: {data['metadata']['id']}")
                mgr = ResearchManagerV6(data)
                mgr.run_and_save()
                self.send_response(200); self.end_headers(); self.wfile.write(b"OK")

if __name__ == "__main__":
    port = 8888
    print(f"🚀 V6.4 全能控制塔启动: http://127.0.0.1:{port}")
    server = HTTPServer(('127.0.0.1', port), V6UnifiedHandler)
    server.serve_forever()