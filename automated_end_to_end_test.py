#!/usr/bin/env python3
"""
自动化端到端测试脚本
无需用户交互的端到端测试，用于验证系统基本功能
"""

import os
import sys
import time
import json
import threading
import tempfile
from pathlib import Path
from typing import Optional, Dict, Any
import logging

# 添加 src 目录到路径
sys.path.insert(0, str(Path(__file__).parent / "src"))

from src.config import ConfigManager
from src.app import Application
from src.models import AppConfig
from src.audio.capture import AudioCaptureModule


class AutomatedEndToEndTester:
    """自动化端到端测试器"""
    
    def __init__(self):
        self.test_results = {
            "config_loading": False,
            "device_detection": False,
            "app_initialization": False,
            "app_startup": False,
            "graceful_shutdown": False,
            "basic_functionality": False
        }
        
        self.app: Optional[Application] = None
        self.errors = []
        
        # 设置日志
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(levelname)s - %(message)s'
        )
        self.logger = logging.getLogger(__name__)
    
    def run_all_tests(self) -> Dict[str, Any]:
        """运行所有自动化测试"""
        self.logger.info("开始自动化端到端测试...")
        
        try:
            # 1. 测试配置加载
            self.test_config_loading()
            
            # 2. 测试设备检测
            self.test_device_detection()
            
            # 3. 测试应用程序初始化
            self.test_app_initialization()
            
            # 4. 测试应用程序启动
            self.test_app_startup()
            
            # 5. 测试基本功能（短时间运行）
            self.test_basic_functionality()
            
            # 6. 测试优雅停止
            self.test_graceful_shutdown()
            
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
            
            self.logger.info(f"找到 {len(devices)} 个音频设备")
            for device in devices[:3]:  # 只显示前3个设备
                self.logger.info(f"  - {device.name} (索引: {device.index})")
            
            if len(devices) > 3:
                self.logger.info(f"  ... 还有 {len(devices) - 3} 个设备")
            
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
            self.logger.info(f"初始化后健康状态: running={health.get('running', False)}")
            
            self.test_results["app_initialization"] = True
            self.logger.info("✓ 应用程序初始化测试通过")
            
        except Exception as e:
            self.logger.error(f"✗ 应用程序初始化测试失败: {e}")
            self.errors.append(f"应用程序初始化失败: {e}")
    
    def test_app_startup(self) -> None:
        """测试应用程序启动"""
        self.logger.info("测试 4: 应用程序启动...")
        
        if not self.app:
            self.logger.error("应用程序未初始化，跳过启动测试")
            return
        
        try:
            # 启动应用程序
            self.logger.info("启动应用程序...")
            self.app.start()
            
            # 等待系统稳定
            time.sleep(3)
            
            if self.app.is_running():
                self.test_results["app_startup"] = True
                self.logger.info("✓ 应用程序启动测试通过")
            else:
                self.logger.error("✗ 应用程序启动后未运行")
                self.errors.append("应用程序启动失败")
            
        except Exception as e:
            self.logger.error(f"✗ 应用程序启动测试失败: {e}")
            self.errors.append(f"应用程序启动失败: {e}")
    
    def test_basic_functionality(self) -> None:
        """测试基本功能（短时间运行）"""
        self.logger.info("测试 5: 基本功能（10秒运行测试）...")
        
        if not self.app or not self.app.is_running():
            self.logger.error("应用程序未运行，跳过功能测试")
            return
        
        try:
            # 运行10秒并监控状态
            test_duration = 10
            start_time = time.time()
            
            self.logger.info(f"监控系统运行 {test_duration} 秒...")
            
            while (time.time() - start_time) < test_duration and self.app.is_running():
                time.sleep(1)
                
                # 每3秒检查一次状态
                if int(time.time() - start_time) % 3 == 0:
                    health = self.app.get_health_status()
                    stats = health.get("statistics", {})
                    uptime = health.get("uptime_seconds", 0)
                    segments = stats.get("segments_processed", 0)
                    
                    self.logger.info(f"运行状态: 时间={uptime:.1f}s, 处理片段={segments}")
            
            # 检查最终状态
            if self.app.is_running():
                final_health = self.app.get_health_status()
                final_stats = final_health.get("statistics", {})
                
                # 如果系统能稳定运行10秒，认为基本功能正常
                if final_health.get("uptime_seconds", 0) >= test_duration * 0.8:
                    self.test_results["basic_functionality"] = True
                    self.logger.info("✓ 基本功能测试通过")
                    
                    # 显示统计信息
                    self.logger.info(f"运行统计: "
                                   f"处理片段={final_stats.get('segments_processed', 0)}, "
                                   f"语音片段={final_stats.get('segments_with_speech', 0)}, "
                                   f"错误={final_stats.get('transcription_errors', 0)}")
                else:
                    self.logger.warning("系统运行时间不足")
            else:
                self.logger.error("系统在测试期间停止运行")
                self.errors.append("系统运行不稳定")
            
        except Exception as e:
            self.logger.error(f"✗ 基本功能测试失败: {e}")
            self.errors.append(f"基本功能测试失败: {e}")
    
    def test_graceful_shutdown(self) -> None:
        """测试优雅停止"""
        self.logger.info("测试 6: 优雅停止...")
        
        if not self.app or not self.app.is_running():
            self.logger.warning("应用程序未运行，跳过停止测试")
            return
        
        try:
            # 发送停止信号
            self.logger.info("发送停止信号...")
            stop_start_time = time.time()
            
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
    
    def create_test_config(self) -> AppConfig:
        """创建测试配置"""
        config = AppConfig()
        config.output.console = True
        config.output.file_path = None  # 不输出到文件
        config.model.size = "tiny"  # 使用最小模型
        config.segment.duration = 2.0
        config.vad.enabled = True
        
        return config
    
    def cleanup(self) -> None:
        """清理资源"""
        try:
            if self.app and self.app.is_running():
                self.app.stop()
                time.sleep(1)  # 等待停止完成
        except Exception as e:
            self.logger.warning(f"清理资源时出错: {e}")
    
    def generate_report(self) -> Dict[str, Any]:
        """生成测试报告"""
        passed_tests = sum(1 for result in self.test_results.values() if result)
        total_tests = len(self.test_results)
        success_rate = passed_tests / total_tests * 100
        
        report = {
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
            "test_type": "automated_basic_functionality",
            "summary": {
                "total_tests": total_tests,
                "passed_tests": passed_tests,
                "failed_tests": total_tests - passed_tests,
                "success_rate": f"{success_rate:.1f}%"
            },
            "test_results": self.test_results,
            "errors": self.errors,
            "acceptance_criteria": {
                "system_initialization": self.test_results["app_initialization"],
                "system_startup": self.test_results["app_startup"],
                "stable_operation": self.test_results["basic_functionality"],
                "graceful_shutdown": self.test_results["graceful_shutdown"]
            }
        }
        
        return report


def print_report(report: Dict[str, Any]) -> None:
    """打印测试报告"""
    print("\n" + "=" * 80)
    print("自动化端到端测试报告")
    print("=" * 80)
    
    print(f"\n测试时间: {report['timestamp']}")
    print(f"测试类型: {report['test_type']}")
    print(f"总测试数: {report['summary']['total_tests']}")
    print(f"通过测试: {report['summary']['passed_tests']}")
    print(f"失败测试: {report['summary']['failed_tests']}")
    print(f"成功率: {report['summary']['success_rate']}")
    
    print("\n详细结果:")
    print("-" * 50)
    for test_name, result in report['test_results'].items():
        status = "✓ 通过" if result else "✗ 失败"
        print(f"{test_name:<25} {status}")
    
    if report['errors']:
        print("\n错误信息:")
        print("-" * 50)
        for error in report['errors']:
            print(f"• {error}")
    
    print("\n验收标准检查:")
    print("-" * 50)
    
    criteria = report['acceptance_criteria']
    all_passed = True
    
    for criterion, passed in criteria.items():
        status = "✓ 满足" if passed else "✗ 不满足"
        print(f"{criterion:<25} {status}")
        if not passed:
            all_passed = False
    
    print("\n" + "=" * 80)
    if all_passed:
        print("🎉 基本功能测试通过！系统可以正常初始化、启动和停止。")
        print("\n注意: 这是基础功能测试，完整的端到端测试需要:")
        print("• 播放音频内容以测试实际转写功能")
        print("• 验证转写延迟和准确性")
        print("• 长时间运行稳定性测试")
    else:
        print("⚠️  基本功能测试未完全通过，请查看错误信息。")
    print("=" * 80)


def main():
    """主函数"""
    print("本地音频转文本系统 - 自动化端到端测试")
    print("=" * 60)
    print("此测试将自动验证系统的基本功能：")
    print("1. 配置加载和验证")
    print("2. 音频设备检测")
    print("3. 应用程序初始化")
    print("4. 应用程序启动")
    print("5. 基本功能运行")
    print("6. 优雅停止功能")
    print("\n开始测试...")
    
    tester = AutomatedEndToEndTester()
    report = tester.run_all_tests()
    print_report(report)
    
    # 保存报告
    report_file = f"automated_test_report_{int(time.time())}.json"
    with open(report_file, 'w', encoding='utf-8') as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    
    print(f"\n详细报告已保存到: {report_file}")
    
    # 返回退出代码
    success_rate = float(report['summary']['success_rate'].rstrip('%'))
    return 0 if success_rate >= 80 else 1


if __name__ == "__main__":
    exit_code = main()
    sys.exit(exit_code)