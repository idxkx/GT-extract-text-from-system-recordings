#!/usr/bin/env python3
"""
WebSocket 客户端演示

本脚本演示如何连接到 WebSocket 输出处理器并接收实时转写数据。
可以用于验证 WebSocket 输出功能是否正常工作。
"""

import asyncio
import json
import websockets
import threading
import time
from datetime import datetime

# 导入系统模块
from src.models import TranscriptionResult, TranscriptionSegment, AudioSegment
from src.output import WebSocketOutputHandler
import numpy as np


class WebSocketClientDemo:
    """WebSocket 客户端演示"""
    
    def __init__(self):
        self.received_messages = []
        self.running = False
    
    async def client_handler(self, uri: str):
        """WebSocket 客户端处理器"""
        try:
            print(f"正在连接到 {uri}...")
            async with websockets.connect(uri) as websocket:
                print(f"✓ 成功连接到 WebSocket 服务器")
                print("等待接收消息...")
                print("-" * 50)
                
                while self.running:
                    try:
                        message = await asyncio.wait_for(websocket.recv(), timeout=1.0)
                        self.received_messages.append(message)
                        
                        # 解析并美化显示消息
                        try:
                            data = json.loads(message)
                            timestamp = data.get("timestamp", "")
                            text = data.get("transcription", {}).get("text", "")
                            language = data.get("transcription", {}).get("language", "")
                            confidence = sum(seg.get("confidence", 0) for seg in data.get("transcription", {}).get("segments", [])) / max(len(data.get("transcription", {}).get("segments", [])), 1)
                            
                            print(f"[{timestamp}] ({language}) {text}")
                            print(f"  置信度: {confidence:.2f}")
                            print(f"  音频时长: {data.get('transcription', {}).get('audio_duration', 0):.1f}s")
                            print("-" * 50)
                            
                        except json.JSONDecodeError:
                            print(f"收到非 JSON 消息: {message[:100]}...")
                            
                    except asyncio.TimeoutError:
                        continue
                    except websockets.exceptions.ConnectionClosed:
                        print("WebSocket 连接已关闭")
                        break
                        
        except Exception as e:
            print(f"WebSocket 客户端错误: {e}")
    
    def create_test_data(self, text_content: str, language: str = "zh") -> tuple[TranscriptionResult, AudioSegment]:
        """创建测试数据"""
        segments = [
            TranscriptionSegment(
                text=text_content,
                start=0.0,
                end=2.0,
                confidence=0.95
            )
        ]
        
        transcription_result = TranscriptionResult(
            segments=segments,
            language=language,
            language_probability=0.98,
            audio_duration=2.0
        )
        
        audio_segment = AudioSegment(
            data=np.random.random(32000),  # 2秒的16kHz音频
            start_time=time.time(),
            end_time=time.time() + 2.0,
            has_speech=True
        )
        
        return transcription_result, audio_segment
    
    def run_demo(self):
        """运行演示"""
        print("WebSocket 输出演示")
        print("=" * 60)
        
        # 启动 WebSocket 服务器
        print("\n1. 启动 WebSocket 服务器...")
        websocket_handler = WebSocketOutputHandler(port=8765, host="127.0.0.1")
        time.sleep(2)  # 等待服务器启动
        
        # 启动客户端
        print("\n2. 启动 WebSocket 客户端...")
        self.running = True
        
        async def demo_async():
            # 启动客户端任务
            client_task = asyncio.create_task(
                self.client_handler("ws://127.0.0.1:8765")
            )
            
            # 等待连接建立
            await asyncio.sleep(1)
            
            # 发送测试数据
            print("\n3. 发送测试转写数据...")
            
            test_messages = [
                ("这是第一条测试消息", "zh"),
                ("This is a test message in English", "en"),
                ("这是另一条中文测试消息", "zh"),
                ("Final test message", "en")
            ]
            
            for i, (text, lang) in enumerate(test_messages, 1):
                print(f"\n发送消息 {i}: {text}")
                transcription_result, audio_segment = self.create_test_data(text, lang)
                websocket_handler.emit(transcription_result, audio_segment)
                await asyncio.sleep(2)  # 间隔2秒
            
            # 等待最后的消息处理
            await asyncio.sleep(2)
            
            # 停止客户端
            self.running = False
            await asyncio.sleep(1)
            
            # 取消客户端任务
            client_task.cancel()
            try:
                await client_task
            except asyncio.CancelledError:
                pass
        
        # 运行演示
        try:
            asyncio.run(demo_async())
        except KeyboardInterrupt:
            print("\n用户中断演示")
        
        # 清理
        print(f"\n4. 清理资源...")
        websocket_handler.close()
        time.sleep(1)
        
        # 显示统计信息
        print(f"\n演示完成！")
        print(f"总共接收到 {len(self.received_messages)} 条消息")
        
        if self.received_messages:
            print("\n接收到的消息摘要:")
            for i, message in enumerate(self.received_messages, 1):
                try:
                    data = json.loads(message)
                    text = data.get("transcription", {}).get("text", "")
                    lang = data.get("transcription", {}).get("language", "")
                    print(f"  {i}. ({lang}) {text}")
                except:
                    print(f"  {i}. [解析失败] {message[:50]}...")


def main():
    """主函数"""
    print("WebSocket 输出处理器演示")
    print("这个演示将启动一个 WebSocket 服务器，然后连接客户端接收转写数据")
    print("按 Ctrl+C 可以随时停止演示")
    print()
    
    demo = WebSocketClientDemo()
    demo.run_demo()
    
    return 0


if __name__ == "__main__":
    exit(main())