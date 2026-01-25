# lianghua/v6_agent/server/autopilot.py
import json
import time
import os
import sys

# 确保能导入 skills
sys.path.append(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "skills"))
from blueprint_parser import BlueprintParser

INBOX_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "task_inbox.json")
PROPOSAL_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "proposal.json")

def run_autopilot():
    print("🤖 V6 自动驾驶建模师已启动，正在监听网页灵感...")
    parser = BlueprintParser() # 初始化建模器
    
    while True:
        if os.path.exists(INBOX_FILE):
            try:
                with open(INBOX_FILE, 'r', encoding='utf-8') as f:
                    task = json.load(f)
                
                print(f"📥 发现新任务: {task['inspiration']}")
                
                # 执行自动化建模逻辑
                strategy_id = f"AUTO_{int(time.time())}"
                name = f"自动建模: {task['inspiration'][:10]}"
                
                # 调用我们在迭代 4 定义的建模专家逻辑
                protocol = parser.generate_protocol(
                    strategy_id, name, task['inspiration'], 
                    f"由 Autopilot 自动转化的灵感: {task['inspiration']}"
                )
                
                # 针对灵感进行的简单关键词匹配增强
                if "激进" in task['inspiration']:
                    protocol["parameters"]["grid_step"] *= 0.5
                    protocol["parameters"]["unit_size"] *= 1.5
                
                # 写入提案，触发网页弹窗
                with open(PROPOSAL_FILE, 'w', encoding='utf-8') as f:
                    json.dump(protocol, f, ensure_ascii=False, indent=2)
                
                print(f"✅ 方案已推送至 UI 弹窗")
                
                # 处理完后删除任务
                os.remove(INBOX_FILE)
            except Exception as e:
                print(f"❌ 建模出错: {e}")
        
        time.sleep(2)

if __name__ == "__main__":
    run_autopilot()
