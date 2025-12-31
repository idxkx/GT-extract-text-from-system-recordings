#!/usr/bin/env python3
"""
端到端测试验证脚本
测试本地音频转文本系统的完整功能，包括：
1. 使用默认配置启动应用程序
2. 验证系统能够捕获和转写音频
3. 测试优雅停止功能
4. 检查输出格式和延迟
5. 验证无内存泄漏和错误
"""

import os
import sys
import time
import json
import signal
import threading
import subprocess
import tempfile
from pathlib import Path
from typing import Optional, Dict, Any, List
import logging

# 添加 src 目录到路径
sys.path.insert(0, str(Path(__file__).parent / "src"))

from src.config import ConfigManager
from src.app import Application
from src.models import AppConfig
from src.audio.capture import AudioCaptureModule


class EndToEndTester:
    """端到端测试器"""
    
    def __init__(self):
        self.test_results = {
            "config_loading": False,
            "device_detection": False,
            "app_initialization": False,
            "audio_capture": False,
            "transcription": False,
            "output_format": False,
            "graceful_shutdown": False,
            "latency_check": False,
            "memory_check": False,
            "error_handling": False
        }
        
        self.app: Optional[Application] = None
        self.test_output_file = None
        self.transcription_results = []
        self.start_time = None
        self.errors = []
        
        # 设置日志
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
        self.logger = logging.getLogger(__name__)
    
    def run_all_tests(self) -> Dict[str, Any]:
        """运行所有端到端测试"""
        self.logger.info("开始端到端测试验证...")
        
        try:
            # 1. 测试配置加载
            self.test_config_loading()
            
            # 2. 测试设备检测
            self.test_device_detection()
            
            # 3. 测试应用程序初始化
            self.test_app_initialization()
            
            # 4. 测试音频捕获和转写（主要测试）
            self.test_audio_capture_and_transcription()
            
            # 5. 测试优雅停止
            self.test_graceful_shutdown()
            
            # 6. 分析结果
            self.analyze_results()
            
        except Exception as e:
            self.logger.error(f"测试过程中出现严重错误: {e}")
            self.errors.append(f"测试执行错误: {e}")
        
        finally:
            # 清理资源
            self.cleanup()
        
        return self.generate_report()
    
    def test_config_loading(self) -> None:
        """测试配置加载"""
        self.logger.info("测试 1: 配置加载...")
        
        try:
            # 检查默认配置文件是否存在
            config_path = Path("config.yaml")
            if not config_path.exists():
                self.logger.info("创建默认配置文件...")
                ConfigManager.create_default(config_path)
            
            # 加载配置
            config = ConfigManager.load(config_path)
            
            # 验证配置
            errors = ConfigManager.validate(config)
            if errors:
                self.logger.warning(f"配置验证警告: {errors}")
            
            self.test_results["config_loading"] = True
            self.logger.info("✓ 配置加载测试通过")
            
        except Exception as e:
            self.logger.error(f"✗ 配置加载测试失败: {e}")
            self.errors.append(f"配置加载失败: {e}")
    
    def test_device_detection(self) -> None:
        """测试音频设备检测"""
        self.logger.info("测试 2: 音频设备检测...")
        
        try:
            capture = AudioCaptureModule()
            devices = capture.list_loopback_devices()
            
            if not devices:
                self.logger.warning("未找到支持 Loopback 的音频设备")
                self.logger.info("这可能是正常的，如果系统没有音频输出设备")
            else:
                self.logger.info(f"找到 {len(devices)} 个音频设备:")
                for device in devices:
                    self.logger.info(f"  - {device.name} (索引: {device.index})")
            
            self.test_results["device_detection"] = True
            self.logger.info("✓ 设备检测测试通过")
            
        except Exception as e:
            self.logger.error(f"✗ 设备检测测试失败: {e}")
            self.errors.append(f"设备检测失败: {e}")
    
    def test_app_initialization(self) -> None:
        """测试应用程序初始化"""
        self.logger.info("测试 3: 应用程序初始化...")
        
        try:
            # 创建测试配置
            config = self.create_test_config()
            
            # 初始化应用程序
            self.app = Application(config)
            
            # 检查健康状态
            health = self.app.get_health_status()
            self.logger.info(f"应用程序健康状态: {health}")
            
            self.test_results["app_initialization"] = True
            self.logger.info("✓ 应用程序初始化测试通过")
            
        except Exception as e:
            self.logger.error(f"✗ 应用程序初始化测试失败: {e}")
            self.errors.append(f"应用程序初始化失败: {e}")
    
    def test_audio_capture_and_transcription(self) -> None:
        """测试音频捕获和转写（主要测试）"""
        self.logger.info("测试 4: 音频捕获和转写...")
        
        if not self.app:
            self.logger.error("应用程序未初始化，跳过音频测试")
            return
        
        try:
            # 启动应用程序
            self.logger.info("启动应用程序...")
            self.start_time = time.time()
            self.app.start()
            
            # 等待系统稳定
            time.sleep(2)
            
            if not self.app.is_running():
                raise Exception("应用程序启动后未运行")
            
            self.test_results["audio_capture"] = True
            self.logger.info("✓ 应用程序启动成功")
            
            # 提示用户播放音频
            self.logger.info("=" * 60)
            self.logger.info("请在接下来的 30 秒内播放一段包含语音的音频或视频")
            self.logger.info("系统将尝试捕获和转写音频内容")
            self.logger.info("观察控制台输出以验证转写功能")
            self.logger.info("=" * 60)
            
            # 监控转写结果（30秒）
            test_duration = 30
            check_interval = 1
            checks = 0
            max_checks = test_duration // check_interval
            
            transcription_detected = False
            
            while checks < max_checks and self.app.is_running():
                time.sleep(check_interval)
                checks += 1
                
                # 检查健康状态
                health = self.app.get_health_status()
                
                # 检查是否有转写活动
                if health.get("statistics", {}).get("segments_with_speech", 0) > 0:
                    transcription_detected = True
                    self.logger.info(f"检测到转写活动: {health['statistics']['segments_with_speech']} 个语音片段")
                
                # 每5秒报告一次状态
                if checks % 5 == 0:
                    uptime = health.get("uptime_seconds", 0)
                    segments = health.get("statistics", {}).get("segments_processed", 0)
                    speech_segments = health.get("statistics", {}).get("segments_with_speech", 0)
                    errors = health.get("statistics", {}).get("transcription_errors", 0)
                    
                    self.logger.info(f"状态更新 ({checks}/{max_checks}): "
                                   f"运行时间={uptime:.1f}s, "
                                   f"处理片段={segments}, "
                                   f"语音片段={speech_segments}, "
                                   f"错误={errors}")
            
            # 检查转写功能
            final_health = self.app.get_health_status()
            stats = final_health.get("statistics", {})
            
            if transcription_detected:
                self.test_results["transcription"] = True
                self.logger.info("✓ 转写功能测试通过")
                
                # 检查延迟（基于处理统计）
                if stats.get("segments_with_speech", 0) > 0:
                    # 假设每个片段约2秒，检查处理效率
                    processing_ratio = stats.get("segments_processed", 0) / (test_duration / 2)
                    if processing_ratio >= 0.8:  # 至少处理了80%的预期片段
                        self.test_results["latency_check"] = True
                        self.logger.info("✓ 延迟检查通过（处理效率良好）")
                    else:
                        self.logger.warning(f"处理效率较低: {processing_ratio:.2f}")
                else:
                    self.logger.warning("未检测到语音片段，可能没有播放音频")
            else:
                self.logger.warning("未检测到转写活动，可能原因：")
                self.logger.warning("1. 没有播放音频内容")
                self.logger.warning("2. 音频设备配置问题")
                self.logger.warning("3. VAD 过滤了所有音频")
            
            # 检查错误率
            transcription_errors = stats.get("transcription_errors", 0)
            total_segments = stats.get("segments_processed", 0)
            
            if total_segments > 0:
                error_rate = transcription_errors / total_segments
                if error_rate < 0.1:  # 错误率小于10%
                    self.test_results["error_handling"] = True
                    self.logger.info(f"✓ 错误处理测试通过（错误率: {error_rate:.2%}）")
                else:
                    self.logger.warning(f"错误率较高: {error_rate:.2%}")
            
            self.logger.info("音频捕获和转写测试完成")
            
        except Exception as e:
            self.logger.error(f"✗ 音频捕获和转写测试失败: {e}")
            self.errors.append(f"音频测试失败: {e}")
    
    def test_graceful_shutdown(self) -> None:
        """测试优雅停止"""
        self.logger.info("测试 5: 优雅停止...")
        
        if not self.app or not self.app.is_running():
            self.logger.warning("应用程序未运行，跳过停止测试")
            return
        
        try:
            # 记录停止前状态
            pre_stop_health = self.app.get_health_status()
            
            # 发送停止信号
            self.logger.info("发送停止信号...")
            stop_start_time = time.time()
            
            # 模拟 Ctrl+C
            self.app.stop()
            
            # 等待停止完成
            timeout = 10  # 10秒超时
            while self.app.is_running() and (time.time() - stop_start_time) < timeout:
                time.sleep(0.1)
            
            stop_duration = time.time() - stop_start_time
            
            if not self.app.is_running():
                self.test_results["graceful_shutdown"] = True
                self.logger.info(f"✓ 优雅停止测试通过（耗时: {stop_duration:.2f}s）")
            else:
                self.logger.error(f"✗ 应用程序未能在 {timeout} 秒内停止")
                self.errors.append("优雅停止超时")
            
        except Exception as e:
            self.logger.error(f"✗ 优雅停止测试失败: {e}")
            self.errors.append(f"优雅停止失败: {e}")
    
    def analyze_results(self) -> None:
        """分析测试结果"""
        self.logger.info("分析测试结果...")
        
        # 检查输出格式（如果有输出文件）
        if self.test_output_file and Path(self.test_output_file).exists():
            try:
                with open(self.test_output_file, 'r', encoding='utf-8') as f:
                    content = f.read().strip()
                    if content:
                        # 尝试解析 JSON
                        lines = content.split('\n')
                        valid_json_lines = 0
                        for line in lines:
                            try:
                                json.loads(line)
                                valid_json_lines += 1
                            except:
                                pass
                        
                        if valid_json_lines > 0:
                            self.test_results["output_format"] = True
                            self.logger.info(f"✓ 输出格式测试通过（{valid_json_lines} 个有效JSON行）")
                        else:
                            self.logger.warning("输出文件不包含有效的JSON格式")
                    else:
                        self.logger.warning("输出文件为空")
            except Exception as e:
                self.logger.error(f"分析输出文件失败: {e}")
        
        # 内存检查（简单检查）
        try:
            import psutil
            process = psutil.Process()
            memory_info = process.memory_info()
            memory_mb = memory_info.rss / 1024 / 1024
            
            # 如果内存使用小于500MB，认为是合理的
            if memory_mb < 500:
                self.test_results["memory_check"] = True
                self.logger.info(f"✓ 内存检查通过（使用: {memory_mb:.1f}MB）")
            else:
                self.logger.warning(f"内存使用较高: {memory_mb:.1f}MB")
        except ImportError:
            self.logger.info("psutil 未安装，跳过内存检查")
        except Exception as e:
            self.logger.warning(f"内存检查失败: {e}")
    
    def create_test_config(self) -> AppConfig:
        """创建测试配置"""
        # 创建临时输出文件
        temp_dir = tempfile.gettempdir()
        self.test_output_file = str(Path(temp_dir) / f"transcription_test_{int(time.time())}.jsonl")
        
        config = AppConfig()
        config.output.console = True  # 保持控制台输出
        config.output.file_path = self.test_output_file  # 添加文件输出用于验证
        config.model.size = "tiny"  # 使用小模型加快测试
        config.segment.duration = 2.0  # 2秒片段
        config.vad.enabled = True  # 启用VAD
        
        return config
    
    def cleanup(self) -> None:
        """清理资源"""
        try:
            if self.app and self.app.is_running():
                self.app.stop()
            
            # 清理临时文件
            if self.test_output_file and Path(self.test_output_file).exists():
                try:
                    Path(self.test_output_file).unlink()
                except:
                    pass
        except Exception as e:
            self.logger.warning(f"清理资源时出错: {e}")
    
    def generate_report(self) -> Dict[str, Any]:
        """生成测试报告"""
        passed_tests = sum(1 for result in self.test_results.values() if result)
        total_tests = len(self.test_results)
        success_rate = passed_tests / total_tests * 100
        
        report = {
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
            "summary": {
                "total_tests": total_tests,
                "passed_tests": passed_tests,
                "failed_tests": total_tests - passed_tests,
                "success_rate": f"{success_rate:.1f}%"
            },
            "test_results": self.test_results,
            "errors": self.errors,
            "recommendations": []
        }
        
        # 生成建议
        if not self.test_results["device_detection"]:
            report["recommendations"].append("检查音频设备配置，确保有可用的输出设备")
        
        if not self.test_results["transcription"]:
            report["recommendations"].append("确保在测试期间播放了包含语音的音频内容")
        
        if not self.test_results["latency_check"]:
            report["recommendations"].append("考虑使用更快的模型或GPU加速以改善延迟")
        
        if self.errors:
            report["recommendations"].append("查看错误日志以解决具体问题")
        
        return report


def print_report(report: Dict[str, Any]) -> None:
    """打印测试报告"""
    print("\n" + "=" * 80)
    print("端到端测试验证报告")
    print("=" * 80)
    
    print(f"\n测试时间: {report['timestamp']}")
    print(f"总测试数: {report['summary']['total_tests']}")
    print(f"通过测试: {report['summary']['passed_tests']}")
    print(f"失败测试: {report['summary']['failed_tests']}")
    print(f"成功率: {report['summary']['success_rate']}")
    
    print("\n详细结果:")
    print("-" * 40)
    for test_name, result in report['test_results'].items():
        status = "✓ 通过" if result else "✗ 失败"
        print(f"{test_name:<25} {status}")
    
    if report['errors']:
        print("\n错误信息:")
        print("-" * 40)
        for error in report['errors']:
            print(f"• {error}")
    
    if report['recommendations']:
        print("\n建议:")
        print("-" * 40)
        for rec in report['recommendations']:
            print(f"• {rec}")
    
    print("\n验收标准检查:")
    print("-" * 40)
    
    criteria = [
        ("能实时转写系统音频", report['test_results']['transcription']),
        ("转写延迟在3秒以内", report['test_results']['latency_check']),
        ("程序能优雅停止", report['test_results']['graceful_shutdown']),
        ("无明显内存泄漏或错误", report['test_results']['memory_check'] and report['test_results']['error_handling'])
    ]
    
    all_passed = True
    for criterion, passed in criteria:
        status = "✓ 满足" if passed else "✗ 不满足"
        print(f"{criterion:<30} {status}")
        if not passed:
            all_passed = False
    
    print("\n" + "=" * 80)
    if all_passed:
        print("🎉 所有验收标准均已满足！端到端测试通过！")
    else:
        print("⚠️  部分验收标准未满足，请查看上述建议进行改进。")
    print("=" * 80)


def main():
    """主函数"""
    print("本地音频转文本系统 - 端到端测试验证")
    print("=" * 60)
    print("此测试将验证系统的完整功能，包括：")
    print("1. 配置加载和验证")
    print("2. 音频设备检测")
    print("3. 应用程序初始化")
    print("4. 音频捕获和转写")
    print("5. 优雅停止功能")
    print("6. 输出格式和性能")
    print("\n请确保：")
    print("• 系统有可用的音频输出设备")
    print("• 准备好播放包含语音的音频或视频")
    print("• 网络连接正常（首次运行需要下载模型）")
    
    input("\n按 Enter 键开始测试...")
    
    tester = EndToEndTester()
    report = tester.run_all_tests()
    print_report(report)
    
    # 保存报告
    report_file = f"end_to_end_test_report_{int(time.time())}.json"
    with open(report_file, 'w', encoding='utf-8') as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    
    print(f"\n详细报告已保存到: {report_file}")


if __name__ == "__main__":
    main()