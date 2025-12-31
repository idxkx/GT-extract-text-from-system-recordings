#!/usr/bin/env python3
"""
手动端到端测试脚本
简化版的端到端测试，用于手动验证系统功能
"""

import sys
import time
import signal
from pathlib import Path

# 添加 src 目录到路径
sys.path.insert(0, str(Path(__file__).parent / "src"))

from src.main import main as app_main


def run_manual_test():
    """运行手动测试"""
    print("=" * 80)
    print("本地音频转文本系统 - 手动端到端测试")
    print("=" * 80)
    
    print("\n测试说明:")
    print("1. 系统将使用默认配置启动")
    print("2. 请在系统启动后播放包含语音的音频或视频")
    print("3. 观察控制台输出的实时转写结果")
    print("4. 使用 Ctrl+C 测试优雅停止功能")
    
    print("\n验收标准:")
    print("✓ 能实时转写系统音频")
    print("✓ 转写延迟在 3 秒以内")
    print("✓ 程序能优雅停止")
    print("✓ 无明显内存泄漏或错误")
    
    print("\n准备工作:")
    print("• 确保系统有音频输出设备")
    print("• 准备好要播放的音频/视频内容")
    print("• 确保网络连接（首次运行需下载模型）")
    
    input("\n按 Enter 键开始测试...")
    
    print("\n正在启动系统...")
    print("=" * 80)
    
    # 设置命令行参数模拟
    original_argv = sys.argv
    try:
        # 使用默认配置启动
        sys.argv = ["manual_test", "-v"]  # 启用详细日志
        
        # 运行主程序
        exit_code = app_main()
        
        print("\n=" * 80)
        print("测试完成!")
        print(f"程序退出代码: {exit_code}")
        
        if exit_code == 0:
            print("✓ 程序正常退出")
        else:
            print("✗ 程序异常退出")
        
        print("\n请根据上述输出验证以下标准:")
        print("1. 是否看到了实时转写结果？")
        print("2. 转写延迟是否在 3 秒以内？")
        print("3. Ctrl+C 是否能优雅停止程序？")
        print("4. 是否有明显的错误或异常？")
        
    finally:
        sys.argv = original_argv


if __name__ == "__main__":
    run_manual_test()