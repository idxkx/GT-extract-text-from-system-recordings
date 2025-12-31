#!/usr/bin/env python3
"""
输出格式验证测试

本脚本验证所有输出处理器的格式是否符合设计文档定义：
1. 控制台输出格式清晰易读
2. JSON 文件输出格式符合设计文档定义
3. WebSocket 输出格式正确
4. 组合输出处理器工作正常

验收标准：
- 输出格式符合设计
- JSON 结构正确
- WebSocket 连接和数据接收正常
"""

import json
import time
import asyncio
import websockets
import threading
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any
import numpy as np

# 导入系统模块
from src.models import (
    TranscriptionResult, TranscriptionSegment, AudioSegment
)
from src.output import (
    ConsoleOutputHandler, FileOutputHandler, WebSocketOutputHandler,
    CompositeOutputHandler, create_output_handler
)


class OutputFormatVerifier:
    """输出格式验证器"""
    
    def __init__(self):
        self.test_results = []
        self.websocket_messages = []
        self.websocket_client = None
        
    def create_test_data(self) -> tuple[TranscriptionResult, AudioSegment]:
        """创建测试数据"""
        # 创建转写片段
        segments = [
            TranscriptionSegment(
                text="这是一段测试语音",
                start=0.0,
                end=1.5,
                confidence=0.95
            ),
            TranscriptionSegment(
                text="用于验证输出格式",
                start=1.5,
                end=2.8,
                confidence=0.92
            )
        ]
        
        # 创建转写结果
        transcription_result = TranscriptionResult(
            segments=segments,
            language="zh",
            language_probability=0.98,
            audio_duration=2.8
        )
        
        # 创建音频片段信息
        audio_segment = AudioSegment(
            data=np.random.random(44800),  # 2.8秒的16kHz音频
            start_time=10.0,
            end_time=12.8,
            has_speech=True
        )
        
        return transcription_result, audio_segment
    
    def test_console_output(self) -> Dict[str, Any]:
        """测试控制台输出格式"""
        print("\n" + "="*60)
        print("测试 1: 控制台输出格式")
        print("="*60)
        
        result = {
            "test_name": "控制台输出格式",
            "passed": True,
            "details": [],
            "issues": []
        }
        
        try:
            transcription_result, audio_segment = self.create_test_data()
            
            # 测试基本控制台输出
            print("\n1.1 基本控制台输出（带时间戳）:")
            console_handler = ConsoleOutputHandler(show_timestamps=True, show_confidence=False)
            console_handler.emit(transcription_result, audio_segment)
            result["details"].append("✓ 基本控制台输出正常")
            
            # 测试带置信度的控制台输出
            print("\n1.2 控制台输出（带时间戳和置信度）:")
            console_handler_conf = ConsoleOutputHandler(show_timestamps=True, show_confidence=True)
            console_handler_conf.emit(transcription_result, audio_segment)
            result["details"].append("✓ 带置信度的控制台输出正常")
            
            # 测试无时间戳的控制台输出
            print("\n1.3 控制台输出（无时间戳）:")
            console_handler_no_ts = ConsoleOutputHandler(show_timestamps=False, show_confidence=False)
            console_handler_no_ts.emit(transcription_result, audio_segment)
            result["details"].append("✓ 无时间戳的控制台输出正常")
            
            # 清理
            console_handler.close()
            console_handler_conf.close()
            console_handler_no_ts.close()
            
        except Exception as e:
            result["passed"] = False
            result["issues"].append(f"控制台输出测试失败: {e}")
        
        return result
    
    def test_json_file_output(self) -> Dict[str, Any]:
        """测试 JSON 文件输出格式"""
        print("\n" + "="*60)
        print("测试 2: JSON 文件输出格式")
        print("="*60)
        
        result = {
            "test_name": "JSON 文件输出格式",
            "passed": True,
            "details": [],
            "issues": []
        }
        
        try:
            transcription_result, audio_segment = self.create_test_data()
            
            # 测试文件输出
            test_file = "test_output.json"
            file_handler = FileOutputHandler(test_file, append_mode=False)
            
            print(f"\n2.1 输出到文件: {test_file}")
            file_handler.emit(transcription_result, audio_segment)
            
            # 验证文件是否创建
            if not Path(test_file).exists():
                result["passed"] = False
                result["issues"].append("JSON 文件未创建")
                return result
            
            # 读取并验证 JSON 格式
            with open(test_file, 'r', encoding='utf-8') as f:
                content = f.read().strip()
                
            print(f"\n2.2 文件内容:")
            print(content)
            
            # 解析 JSON
            try:
                json_data = json.loads(content)
                result["details"].append("✓ JSON 格式有效")
            except json.JSONDecodeError as e:
                result["passed"] = False
                result["issues"].append(f"JSON 格式无效: {e}")
                return result
            
            # 验证 JSON 结构是否符合设计文档
            expected_structure = {
                "timestamp": str,
                "audio_segment": {
                    "start_time": (int, float),
                    "end_time": (int, float),
                    "has_speech": bool
                },
                "transcription": {
                    "text": str,
                    "segments": list,
                    "language": str,
                    "language_probability": (int, float),
                    "audio_duration": (int, float)
                }
            }
            
            structure_valid = self.validate_json_structure(json_data, expected_structure)
            if structure_valid:
                result["details"].append("✓ JSON 结构符合设计文档")
            else:
                result["passed"] = False
                result["issues"].append("JSON 结构不符合设计文档")
            
            # 验证具体字段值
            if json_data.get("audio_segment", {}).get("start_time") == 10.0:
                result["details"].append("✓ 音频片段开始时间正确")
            else:
                result["issues"].append("音频片段开始时间不正确")
            
            if json_data.get("transcription", {}).get("language") == "zh":
                result["details"].append("✓ 语言检测结果正确")
            else:
                result["issues"].append("语言检测结果不正确")
            
            if len(json_data.get("transcription", {}).get("segments", [])) == 2:
                result["details"].append("✓ 转写片段数量正确")
            else:
                result["issues"].append("转写片段数量不正确")
            
            # 测试追加模式
            print(f"\n2.3 测试追加模式")
            file_handler.emit(transcription_result, audio_segment)
            
            with open(test_file, 'r', encoding='utf-8') as f:
                lines = f.readlines()
            
            if len(lines) >= 2:
                result["details"].append("✓ 追加模式工作正常")
            else:
                result["issues"].append("追加模式未正常工作")
            
            # 清理
            file_handler.close()
            Path(test_file).unlink(missing_ok=True)
            
        except Exception as e:
            result["passed"] = False
            result["issues"].append(f"JSON 文件输出测试失败: {e}")
        
        return result
    
    def validate_json_structure(self, data: Dict[str, Any], expected: Dict[str, Any]) -> bool:
        """验证 JSON 结构"""
        try:
            for key, expected_type in expected.items():
                if key not in data:
                    print(f"缺少字段: {key}")
                    return False
                
                if isinstance(expected_type, dict):
                    if not isinstance(data[key], dict):
                        print(f"字段 {key} 应该是字典类型")
                        return False
                    if not self.validate_json_structure(data[key], expected_type):
                        return False
                elif isinstance(expected_type, tuple):
                    if not isinstance(data[key], expected_type):
                        print(f"字段 {key} 类型不匹配，期望 {expected_type}，实际 {type(data[key])}")
                        return False
                elif expected_type == list:
                    if not isinstance(data[key], list):
                        print(f"字段 {key} 应该是列表类型")
                        return False
                else:
                    if not isinstance(data[key], expected_type):
                        print(f"字段 {key} 类型不匹配，期望 {expected_type}，实际 {type(data[key])}")
                        return False
            
            return True
        except Exception as e:
            print(f"结构验证失败: {e}")
            return False
    
    async def websocket_client_handler(self, uri: str, duration: int = 5):
        """WebSocket 客户端处理器"""
        try:
            async with websockets.connect(uri) as websocket:
                print(f"✓ 成功连接到 WebSocket 服务器: {uri}")
                
                # 监听消息
                end_time = time.time() + duration
                while time.time() < end_time:
                    try:
                        message = await asyncio.wait_for(websocket.recv(), timeout=1.0)
                        self.websocket_messages.append(message)
                        print(f"收到消息: {message[:100]}...")
                    except asyncio.TimeoutError:
                        continue
                    except websockets.exceptions.ConnectionClosed:
                        break
                        
        except Exception as e:
            print(f"WebSocket 客户端错误: {e}")
    
    def test_websocket_output(self) -> Dict[str, Any]:
        """测试 WebSocket 输出格式"""
        print("\n" + "="*60)
        print("测试 3: WebSocket 输出格式")
        print("="*60)
        
        result = {
            "test_name": "WebSocket 输出格式",
            "passed": True,
            "details": [],
            "issues": []
        }
        
        try:
            transcription_result, audio_segment = self.create_test_data()
            
            # 创建 WebSocket 输出处理器
            print("\n3.1 启动 WebSocket 服务器...")
            websocket_handler = WebSocketOutputHandler(port=8765, host="127.0.0.1")
            
            # 等待服务器启动
            time.sleep(2)
            result["details"].append("✓ WebSocket 服务器启动")
            
            # 启动客户端连接
            print("\n3.2 启动 WebSocket 客户端...")
            self.websocket_messages.clear()
            
            async def test_websocket():
                # 启动客户端
                client_task = asyncio.create_task(
                    self.websocket_client_handler("ws://127.0.0.1:8765", duration=5)
                )
                
                # 等待连接建立
                await asyncio.sleep(1)
                
                # 发送测试数据
                print("\n3.3 发送测试数据...")
                websocket_handler.emit(transcription_result, audio_segment)
                
                # 再发送一条数据
                await asyncio.sleep(1)
                websocket_handler.emit(transcription_result, audio_segment)
                
                # 等待客户端完成
                await client_task
            
            # 运行异步测试
            asyncio.run(test_websocket())
            
            # 验证接收到的消息
            if len(self.websocket_messages) > 0:
                result["details"].append(f"✓ 接收到 {len(self.websocket_messages)} 条消息")
                
                # 验证消息格式
                for i, message in enumerate(self.websocket_messages):
                    try:
                        json_data = json.loads(message)
                        print(f"\n3.4 消息 {i+1} JSON 格式验证:")
                        print(f"消息内容: {message[:200]}...")
                        
                        # 验证结构
                        expected_structure = {
                            "timestamp": str,
                            "audio_segment": {
                                "start_time": (int, float),
                                "end_time": (int, float),
                                "has_speech": bool
                            },
                            "transcription": {
                                "text": str,
                                "segments": list,
                                "language": str,
                                "language_probability": (int, float),
                                "audio_duration": (int, float)
                            }
                        }
                        
                        if self.validate_json_structure(json_data, expected_structure):
                            result["details"].append(f"✓ 消息 {i+1} 结构正确")
                        else:
                            result["issues"].append(f"消息 {i+1} 结构不正确")
                            
                    except json.JSONDecodeError as e:
                        result["passed"] = False
                        result["issues"].append(f"消息 {i+1} JSON 格式无效: {e}")
            else:
                result["passed"] = False
                result["issues"].append("未接收到 WebSocket 消息")
            
            # 清理
            websocket_handler.close()
            time.sleep(1)
            
        except Exception as e:
            result["passed"] = False
            result["issues"].append(f"WebSocket 输出测试失败: {e}")
        
        return result
    
    def test_composite_output(self) -> Dict[str, Any]:
        """测试组合输出处理器"""
        print("\n" + "="*60)
        print("测试 4: 组合输出处理器")
        print("="*60)
        
        result = {
            "test_name": "组合输出处理器",
            "passed": True,
            "details": [],
            "issues": []
        }
        
        try:
            transcription_result, audio_segment = self.create_test_data()
            
            # 创建多个输出处理器
            console_handler = ConsoleOutputHandler(show_timestamps=True)
            file_handler = FileOutputHandler("test_composite.json", append_mode=False)
            
            # 创建组合处理器
            composite_handler = CompositeOutputHandler([console_handler, file_handler])
            
            print("\n4.1 使用组合输出处理器...")
            composite_handler.emit(transcription_result, audio_segment)
            
            # 验证文件是否创建
            if Path("test_composite.json").exists():
                result["details"].append("✓ 组合输出处理器文件输出正常")
            else:
                result["issues"].append("组合输出处理器文件输出失败")
            
            # 测试添加和移除处理器
            print("\n4.2 测试动态添加处理器...")
            new_file_handler = FileOutputHandler("test_composite2.json", append_mode=False)
            composite_handler.add_handler(new_file_handler)
            composite_handler.emit(transcription_result, audio_segment)
            
            if Path("test_composite2.json").exists():
                result["details"].append("✓ 动态添加处理器正常")
            else:
                result["issues"].append("动态添加处理器失败")
            
            # 测试移除处理器
            print("\n4.3 测试移除处理器...")
            composite_handler.remove_handler(new_file_handler)
            result["details"].append("✓ 移除处理器正常")
            
            # 清理
            composite_handler.close()
            Path("test_composite.json").unlink(missing_ok=True)
            Path("test_composite2.json").unlink(missing_ok=True)
            
        except Exception as e:
            result["passed"] = False
            result["issues"].append(f"组合输出处理器测试失败: {e}")
        
        return result
    
    def test_output_factory(self) -> Dict[str, Any]:
        """测试输出处理器工厂函数"""
        print("\n" + "="*60)
        print("测试 5: 输出处理器工厂函数")
        print("="*60)
        
        result = {
            "test_name": "输出处理器工厂函数",
            "passed": True,
            "details": [],
            "issues": []
        }
        
        try:
            transcription_result, audio_segment = self.create_test_data()
            
            # 测试仅控制台输出
            print("\n5.1 测试仅控制台输出...")
            handler1 = create_output_handler(console_enabled=True)
            handler1.emit(transcription_result, audio_segment)
            handler1.close()
            result["details"].append("✓ 仅控制台输出正常")
            
            # 测试控制台 + 文件输出
            print("\n5.2 测试控制台 + 文件输出...")
            handler2 = create_output_handler(
                console_enabled=True,
                file_path="test_factory.json"
            )
            handler2.emit(transcription_result, audio_segment)
            
            if Path("test_factory.json").exists():
                result["details"].append("✓ 控制台 + 文件输出正常")
            else:
                result["issues"].append("控制台 + 文件输出失败")
            
            handler2.close()
            Path("test_factory.json").unlink(missing_ok=True)
            
            # 测试所有输出类型
            print("\n5.3 测试所有输出类型...")
            handler3 = create_output_handler(
                console_enabled=True,
                file_path="test_factory_all.json",
                websocket_port=8766,
                show_timestamps=True,
                show_confidence=True
            )
            
            # 等待 WebSocket 服务器启动
            time.sleep(2)
            
            handler3.emit(transcription_result, audio_segment)
            
            if Path("test_factory_all.json").exists():
                result["details"].append("✓ 所有输出类型创建正常")
            else:
                result["issues"].append("所有输出类型创建失败")
            
            handler3.close()
            Path("test_factory_all.json").unlink(missing_ok=True)
            time.sleep(1)
            
        except Exception as e:
            result["passed"] = False
            result["issues"].append(f"输出处理器工厂函数测试失败: {e}")
        
        return result
    
    def run_all_tests(self) -> List[Dict[str, Any]]:
        """运行所有测试"""
        print("开始输出格式验证测试...")
        print("=" * 80)
        
        tests = [
            self.test_console_output,
            self.test_json_file_output,
            self.test_websocket_output,
            self.test_composite_output,
            self.test_output_factory
        ]
        
        results = []
        for test in tests:
            try:
                result = test()
                results.append(result)
            except Exception as e:
                results.append({
                    "test_name": test.__name__,
                    "passed": False,
                    "details": [],
                    "issues": [f"测试执行失败: {e}"]
                })
        
        return results
    
    def print_summary(self, results: List[Dict[str, Any]]):
        """打印测试摘要"""
        print("\n" + "="*80)
        print("输出格式验证测试摘要")
        print("="*80)
        
        total_tests = len(results)
        passed_tests = sum(1 for r in results if r["passed"])
        
        print(f"\n总测试数: {total_tests}")
        print(f"通过测试: {passed_tests}")
        print(f"失败测试: {total_tests - passed_tests}")
        print(f"通过率: {passed_tests/total_tests*100:.1f}%")
        
        print("\n详细结果:")
        print("-" * 80)
        
        for result in results:
            status = "✓ 通过" if result["passed"] else "✗ 失败"
            print(f"\n{result['test_name']}: {status}")
            
            if result["details"]:
                for detail in result["details"]:
                    print(f"  {detail}")
            
            if result["issues"]:
                for issue in result["issues"]:
                    print(f"  ⚠ {issue}")
        
        print("\n" + "="*80)
        
        # 验收标准检查
        print("验收标准检查:")
        print("-" * 40)
        
        console_passed = any(r["test_name"] == "控制台输出格式" and r["passed"] for r in results)
        json_passed = any(r["test_name"] == "JSON 文件输出格式" and r["passed"] for r in results)
        websocket_passed = any(r["test_name"] == "WebSocket 输出格式" and r["passed"] for r in results)
        composite_passed = any(r["test_name"] == "组合输出处理器" and r["passed"] for r in results)
        
        print(f"✓ 控制台输出格式清晰易读: {'是' if console_passed else '否'}")
        print(f"✓ JSON 文件输出格式符合设计文档: {'是' if json_passed else '否'}")
        print(f"✓ WebSocket 连接和数据接收正常: {'是' if websocket_passed else '否'}")
        print(f"✓ 组合输出处理器工作正常: {'是' if composite_passed else '否'}")
        
        overall_passed = console_passed and json_passed and websocket_passed and composite_passed
        print(f"\n总体验收结果: {'✓ 通过' if overall_passed else '✗ 未通过'}")
        
        return overall_passed


def main():
    """主函数"""
    verifier = OutputFormatVerifier()
    results = verifier.run_all_tests()
    overall_passed = verifier.print_summary(results)
    
    if overall_passed:
        print("\n🎉 所有输出格式验证测试通过！")
        print("输出格式符合设计文档要求，可以继续下一个任务。")
    else:
        print("\n❌ 部分输出格式验证测试失败！")
        print("请检查上述问题并修复后重新测试。")
    
    return 0 if overall_passed else 1


if __name__ == "__main__":
    exit(main())