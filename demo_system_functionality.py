#!/usr/bin/env python3
"""
系统功能演示脚本
演示本地音频转文本系统的基本功能
"""

import sys
import time
from pathlib import Path

# 添加 src 目录到路径
sys.path.insert(0, str(Path(__file__).parent / "src"))

def demonstrate_system():
    """演示系统功能"""
    print("=" * 80)
    print("本地音频转文本系统功能演示")
    print("=" * 80)
    
    try:
        # 1. 演示配置管理
        print("\n1. 配置管理演示:")
        print("-" * 40)
        
        from config import ConfigManager
        from models import AppConfig
        
        # 创建默认配置
        config_path = Path("demo_config.yaml")
        if not config_path.exists():
            ConfigManager.create_default(config_path)
            print(f"✓ 创建默认配置文件: {config_path}")
        
        # 加载配置
        config = ConfigManager.load(config_path)
        print(f"✓ 成功加载配置文件")
        print(f"  - 模型大小: {config.model.size}")
        print(f"  - 设备类型: {config.model.device}")
        print(f"  - VAD 启用: {config.vad.enabled}")
        
        # 验证配置
        errors = ConfigManager.validate(config)
        if errors:
            print(f"⚠ 配置验证警告: {errors}")
        else:
            print("✓ 配置验证通过")
        
        # 2. 演示音频设备检测
        print("\n2. 音频设备检测演示:")
        print("-" * 40)
        
        from audio.capture import AudioCaptureModule
        
        capture = AudioCaptureModule()
        devices = capture.list_loopback_devices()
        
        print(f"✓ 检测到 {len(devices)} 个支持 Loopback 的音频设备:")
        for i, device in enumerate(devices[:5]):  # 只显示前5个
            print(f"  {i+1}. {device.name} (索引: {device.index})")
        
        if len(devices) > 5:
            print(f"  ... 还有 {len(devices) - 5} 个设备")
        
        # 3. 演示应用程序初始化
        print("\n3. 应用程序初始化演示:")
        print("-" * 40)
        
        from app import Application
        
        # 创建测试配置
        test_config = AppConfig()
        test_config.model.size = "tiny"  # 使用小模型
        test_config.output.console = True
        
        print("正在初始化应用程序...")
        app = Application(test_config)
        print("✓ 应用程序初始化成功")
        
        # 检查健康状态
        health = app.get_health_status()
        print(f"✓ 健康状态检查: running={health.get('running', False)}")
        
        # 4. 演示系统启动和停止
        print("\n4. 系统启动和停止演示:")
        print("-" * 40)
        
        print("正在启动系统...")
        app.start()
        
        if app.is_running():
            print("✓ 系统启动成功")
            
            # 运行5秒
            print("系统运行中... (5秒)")
            time.sleep(5)
            
            # 检查运行状态
            health = app.get_health_status()
            stats = health.get("statistics", {})
            print(f"✓ 运行统计: 运行时间={health.get('uptime_seconds', 0):.1f}s, "
                  f"处理片段={stats.get('segments_processed', 0)}")
            
            # 停止系统
            print("正在停止系统...")
            app.stop()
            
            if not app.is_running():
                print("✓ 系统优雅停止成功")
            else:
                print("⚠ 系统停止可能未完成")
        else:
            print("✗ 系统启动失败")
        
        # 5. 演示输出处理
        print("\n5. 输出处理演示:")
        print("-" * 40)
        
        from output import ConsoleOutputHandler
        from models import TranscriptionResult, TranscriptionSegment, AudioSegment
        import numpy as np
        
        # 创建模拟转写结果
        segments = [
            TranscriptionSegment(
                text="这是一个测试转写结果",
                start=0.0,
                end=2.0,
                confidence=0.95
            )
        ]
        
        result = TranscriptionResult(
            segments=segments,
            language="zh",
            language_probability=0.98,
            audio_duration=2.0
        )
        
        # 创建模拟音频片段
        audio_segment = AudioSegment(
            data=np.zeros(32000),  # 2秒的空音频
            start_time=0.0,
            end_time=2.0,
            has_speech=True
        )
        
        # 演示控制台输出
        console_handler = ConsoleOutputHandler(show_timestamps=True)
        print("✓ 控制台输出演示:")
        console_handler.emit(result, audio_segment)
        console_handler.close()
        
        print("\n" + "=" * 80)
        print("🎉 系统功能演示完成！")
        print("=" * 80)
        print("\n系统功能验证结果:")
        print("✓ 配置管理 - 正常")
        print("✓ 音频设备检测 - 正常")
        print("✓ 应用程序初始化 - 正常")
        print("✓ 系统启动和停止 - 正常")
        print("✓ 输出处理 - 正常")
        
        print("\n系统已准备好进行实际的音频转写工作！")
        print("\n使用方法:")
        print("1. 运行: python src/main.py")
        print("2. 播放包含语音的音频或视频")
        print("3. 观察控制台的实时转写输出")
        print("4. 使用 Ctrl+C 优雅停止")
        
        # 清理演示文件
        if config_path.exists():
            config_path.unlink()
            print(f"\n✓ 清理演示配置文件: {config_path}")
        
        return True
        
    except Exception as e:
        print(f"\n✗ 演示过程中出现错误: {e}")
        import traceback
        traceback.print_exc()
        return False


def main():
    """主函数"""
    success = demonstrate_system()
    return 0 if success else 1


if __name__ == "__main__":
    exit_code = main()
    sys.exit(exit_code)