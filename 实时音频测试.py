#!/usr/bin/env python3
"""
实时音频测试工具
生成测试音频并验证转写功能
"""

import numpy as np
import wave
import threading
import time
import subprocess
import sys
import os

def generate_test_audio():
    """生成包含语音模式的测试音频"""
    print("🎵 生成测试音频...")
    
    # 音频参数
    sample_rate = 44100
    duration = 5  # 5秒
    
    # 生成复杂的音频信号（模拟语音）
    t = np.linspace(0, duration, int(sample_rate * duration))
    
    # 基础频率（模拟人声）
    freq1 = 200  # 基频
    freq2 = 400  # 谐波
    freq3 = 800  # 高频成分
    
    # 生成复合信号
    signal = (
        0.3 * np.sin(2 * np.pi * freq1 * t) +
        0.2 * np.sin(2 * np.pi * freq2 * t) +
        0.1 * np.sin(2 * np.pi * freq3 * t)
    )
    
    # 添加调制（模拟语音变化）
    modulation = 0.5 + 0.5 * np.sin(2 * np.pi * 2 * t)  # 2Hz调制
    signal = signal * modulation
    
    # 添加一些噪声
    noise = 0.05 * np.random.randn(len(signal))
    signal = signal + noise
    
    # 归一化
    signal = signal / np.max(np.abs(signal)) * 0.8
    
    # 转换为16位整数
    signal_int = (signal * 32767).astype(np.int16)
    
    # 保存为WAV文件
    filename = "test_audio.wav"
    with wave.open(filename, 'w') as wav_file:
        wav_file.setnchannels(1)  # 单声道
        wav_file.setsampwidth(2)  # 16位
        wav_file.setframerate(sample_rate)
        wav_file.writeframes(signal_int.tobytes())
    
    print(f"✅ 测试音频已生成: {filename}")
    return filename

def play_audio_loop(filename):
    """循环播放音频"""
    print(f"🔄 开始循环播放: {filename}")
    
    try:
        while True:
            # 使用系统默认播放器播放
            if os.name == 'nt':  # Windows
                os.system(f'start /min "" "{filename}"')
            else:  # Linux/Mac
                os.system(f'aplay "{filename}" > /dev/null 2>&1')
            
            time.sleep(6)  # 等待播放完成
    except KeyboardInterrupt:
        print("🛑 停止播放音频")

def test_transcription():
    """测试转写功能"""
    print("🔬 开始转写测试...")
    
    # 生成测试音频
    audio_file = generate_test_audio()
    
    print("\n📋 测试步骤:")
    print("1. 系统将开始播放测试音频")
    print("2. 同时启动转写系统")
    print("3. 观察是否有转写输出")
    print("4. 按 Ctrl+C 停止测试")
    print()
    
    input("按回车键开始测试...")
    
    # 启动音频播放线程
    audio_thread = threading.Thread(target=play_audio_loop, args=(audio_file,))
    audio_thread.daemon = True
    audio_thread.start()
    
    print("🎵 测试音频播放中...")
    time.sleep(2)  # 等待音频开始播放
    
    try:
        # 启动转写系统
        print("🚀 启动转写系统...")
        cmd = [
            sys.executable, "src/main.py",
            "--model-size", "tiny",
            "--language", "zh",
            "-v"
        ]
        
        subprocess.run(cmd)
        
    except KeyboardInterrupt:
        print("\n✅ 测试完成")
    except Exception as e:
        print(f"\n❌ 测试失败: {e}")
    finally:
        # 清理测试文件
        try:
            os.remove(audio_file)
            print(f"🗑️  已删除测试文件: {audio_file}")
        except:
            pass

def main():
    print("🎯 实时音频转写测试")
    print("=" * 40)
    print()
    print("这个测试将:")
    print("1. 生成模拟语音的测试音频")
    print("2. 循环播放测试音频")
    print("3. 启动转写系统")
    print("4. 验证是否能检测到音频并转写")
    print()
    
    choice = input("是否开始测试? (y/N): ").strip().lower()
    if choice in ['y', 'yes', '是']:
        test_transcription()
    else:
        print("测试已取消")

if __name__ == "__main__":
    main()