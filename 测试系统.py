#!/usr/bin/env python3
"""
简单的系统测试脚本
用于验证本地音频转文本系统是否正常工作
"""

import subprocess
import time
import sys
from pathlib import Path

def test_system():
    """测试系统基本功能"""
    print("🚀 开始测试本地音频转文本系统...")
    print()
    
    # 测试 1: 检查配置文件
    print("📋 测试 1: 检查配置文件...")
    config_path = Path("config.yaml")
    if config_path.exists():
        print("✅ 配置文件存在")
    else:
        print("❌ 配置文件不存在，正在创建...")
        result = subprocess.run([sys.executable, "src/main.py", "--create-config"], 
                              capture_output=True, text=True)
        if result.returncode == 0:
            print("✅ 配置文件创建成功")
        else:
            print(f"❌ 配置文件创建失败: {result.stderr}")
            return False
    
    # 测试 2: 检查音频设备
    print("\n🎵 测试 2: 检查音频设备...")
    result = subprocess.run([sys.executable, "src/main.py", "--list-devices"], 
                          capture_output=True, text=True)
    if result.returncode == 0:
        print("✅ 音频设备检测成功")
        # 显示设备信息
        lines = result.stdout.split('\n')
        for line in lines:
            if '个可用的音频输出设备' in line:
                print(f"   {line.strip()}")
                break
    else:
        print(f"❌ 音频设备检测失败: {result.stderr}")
        return False
    
    # 测试 3: 快速启动测试（5秒）
    print("\n⚡ 测试 3: 快速启动测试（5秒）...")
    print("   正在启动系统...")
    
    try:
        # 启动系统进程
        process = subprocess.Popen([sys.executable, "src/main.py", "--model-size", "tiny"], 
                                 stdout=subprocess.PIPE, 
                                 stderr=subprocess.PIPE, 
                                 text=True)
        
        # 等待 5 秒
        time.sleep(5)
        
        # 检查进程是否还在运行
        if process.poll() is None:
            print("✅ 系统启动成功，正在运行")
            
            # 优雅停止进程
            process.terminate()
            try:
                process.wait(timeout=3)
                print("✅ 系统优雅停止成功")
            except subprocess.TimeoutExpired:
                process.kill()
                print("⚠️  系统强制停止")
        else:
            # 进程已经退出，检查错误
            stdout, stderr = process.communicate()
            print(f"❌ 系统启动失败")
            print(f"   错误信息: {stderr}")
            return False
            
    except Exception as e:
        print(f"❌ 启动测试失败: {e}")
        return False
    
    print("\n🎉 所有测试通过！系统可以正常使用。")
    print()
    print("📖 使用说明:")
    print("   1. 基本启动: python src/main.py")
    print("   2. 中文优化: python src/main.py --language zh")
    print("   3. 保存文件: python src/main.py --output-file result.jsonl")
    print("   4. 查看帮助: python src/main.py --help")
    print()
    print("💡 提示:")
    print("   - 播放包含语音的音频/视频来测试转写功能")
    print("   - 使用 Ctrl+C 可以优雅停止程序")
    print("   - 首次使用建议先用 tiny 模型测试")
    
    return True

if __name__ == "__main__":
    success = test_system()
    sys.exit(0 if success else 1)