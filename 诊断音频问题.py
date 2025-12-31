#!/usr/bin/env python3
"""
音频转写问题诊断脚本
帮助用户找出为什么系统启动了但没有转写输出
"""

import subprocess
import sys
import time
import json
from pathlib import Path

def print_header():
    print("🔍 音频转写问题诊断工具")
    print("=" * 50)
    print()

def check_audio_devices():
    """检查音频设备"""
    print("📱 步骤 1: 检查音频设备...")
    try:
        result = subprocess.run([sys.executable, "src/main.py", "--list-devices"], 
                              capture_output=True, text=True, check=True)
        
        lines = result.stdout.split('\n')
        device_count = 0
        devices = []
        
        for line in lines:
            if '个可用的音频输出设备' in line:
                device_count = int(line.split()[1])
            elif line.strip() and '索引' not in line and '----' not in line and '使用说明' not in line:
                if line.strip() and any(char.isdigit() for char in line[:10]):
                    devices.append(line.strip())
        
        print(f"✅ 找到 {device_count} 个音频设备")
        for i, device in enumerate(devices[:3]):  # 显示前3个
            print(f"   {i+1}. {device}")
        
        if device_count == 0:
            print("❌ 问题: 没有找到支持 Loopback 的音频设备")
            print("💡 解决方案:")
            print("   1. 确保音响/耳机已连接并正在播放声音")
            print("   2. 检查 Windows 音频设置")
            print("   3. 重启音频驱动")
            return False
        
        return True
        
    except Exception as e:
        print(f"❌ 设备检测失败: {e}")
        return False

def check_config():
    """检查配置文件"""
    print("\n⚙️ 步骤 2: 检查配置文件...")
    
    config_path = Path("config.yaml")
    if not config_path.exists():
        print("❌ 配置文件不存在")
        return False
    
    try:
        with open(config_path, 'r', encoding='utf-8') as f:
            content = f.read()
        
        print("✅ 配置文件存在")
        
        # 检查关键配置
        if 'vad:' in content and 'enabled: true' in content:
            print("✅ VAD (语音活动检测) 已启用")
            if 'threshold: 0.5' in content:
                print("⚠️  VAD 阈值为 0.5 (可能过高)")
                print("💡 建议: 降低到 0.3 以捕获更多语音")
        
        if 'segment:' in content:
            print("✅ 音频分段配置正常")
        
        return True
        
    except Exception as e:
        print(f"❌ 读取配置文件失败: {e}")
        return False

def test_with_debug():
    """使用调试模式测试"""
    print("\n🔬 步骤 3: 调试模式测试...")
    print("正在启动调试模式 (10秒测试)...")
    
    try:
        # 启动系统进程，使用详细日志
        process = subprocess.Popen([
            sys.executable, "src/main.py", 
            "--model-size", "tiny", 
            "--language", "zh", 
            "-v"  # 详细日志
        ], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        
        # 等待 10 秒
        time.sleep(10)
        
        # 检查进程状态
        if process.poll() is None:
            print("✅ 系统正在运行")
            
            # 终止进程并获取输出
            process.terminate()
            try:
                stdout, stderr = process.communicate(timeout=3)
                
                # 分析输出
                if "音频采集已启动" in stderr:
                    print("✅ 音频采集正常启动")
                else:
                    print("❌ 音频采集可能有问题")
                
                if "VAD 模型加载成功" in stderr:
                    print("✅ VAD 模型加载成功")
                
                if "选择设备:" in stderr:
                    device_line = [line for line in stderr.split('\n') if "选择设备:" in line]
                    if device_line:
                        print(f"✅ 使用设备: {device_line[0].split('选择设备:')[1].strip()}")
                
                # 检查是否有转写输出
                transcription_lines = [line for line in stderr.split('\n') if '] (zh)' in line or '] (en)' in line]
                if transcription_lines:
                    print("✅ 检测到转写输出!")
                    for line in transcription_lines[:3]:  # 显示前3行
                        print(f"   {line}")
                else:
                    print("❌ 没有检测到转写输出")
                    print("💡 可能原因:")
                    print("   1. 音频信号太弱 (VAD 阈值过高)")
                    print("   2. 音频设备选择错误")
                    print("   3. 音频格式不兼容")
                
            except subprocess.TimeoutExpired:
                process.kill()
                print("⚠️  进程强制终止")
        else:
            stdout, stderr = process.communicate()
            print("❌ 系统启动失败")
            print(f"错误: {stderr}")
            return False
            
    except Exception as e:
        print(f"❌ 调试测试失败: {e}")
        return False
    
    return True

def suggest_solutions():
    """提供解决方案"""
    print("\n💡 解决方案建议:")
    print()
    
    print("🎯 方案 1: 降低 VAD 阈值")
    print("   编辑 config.yaml 文件:")
    print("   vad:")
    print("     threshold: 0.3  # 从 0.5 改为 0.3")
    print()
    
    print("🎯 方案 2: 禁用 VAD (捕获所有音频)")
    print("   编辑 config.yaml 文件:")
    print("   vad:")
    print("     enabled: false")
    print()
    
    print("🎯 方案 3: 指定音频设备")
    print("   1. 运行: python src/main.py --list-devices")
    print("   2. 记下您正在使用的设备索引")
    print("   3. 编辑 config.yaml:")
    print("   audio:")
    print("     device_index: 37  # 替换为您的设备索引")
    print()
    
    print("🎯 方案 4: 测试不同音频源")
    print("   - 播放包含清晰语音的视频")
    print("   - 尝试播放音乐或播客")
    print("   - 确保音量足够大")
    print()
    
    print("🎯 方案 5: 使用详细日志启动")
    print("   python src/main.py -v --log-file debug.log")
    print("   然后查看 debug.log 文件了解详细信息")

def main():
    print_header()
    
    # 步骤 1: 检查设备
    if not check_audio_devices():
        return
    
    # 步骤 2: 检查配置
    if not check_config():
        return
    
    # 步骤 3: 调试测试
    test_with_debug()
    
    # 提供解决方案
    suggest_solutions()
    
    print("\n" + "=" * 50)
    print("🔧 快速修复命令:")
    print("python src/main.py --model-size tiny --language zh -v")
    print("(使用详细日志查看更多信息)")

if __name__ == "__main__":
    main()