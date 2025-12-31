#!/usr/bin/env python3
"""
快速测试转写功能
禁用 VAD，使用最敏感的设置来测试转写
"""

import subprocess
import sys
import time
import threading

def print_instructions():
    print("🎵 快速转写测试")
    print("=" * 40)
    print()
    print("📋 测试步骤:")
    print("1. 系统将在 3 秒后启动")
    print("2. 请立即播放包含语音的音频/视频")
    print("3. 观察控制台输出")
    print("4. 按 Ctrl+C 停止测试")
    print()
    print("💡 建议测试音频:")
    print("- YouTube 视频")
    print("- 音乐播放器")
    print("- 在线会议")
    print("- 播客节目")
    print()

def countdown():
    for i in range(3, 0, -1):
        print(f"⏰ {i} 秒后启动...")
        time.sleep(1)
    print("🚀 启动中...")

def main():
    print_instructions()
    countdown()
    
    try:
        # 使用最敏感的设置启动
        cmd = [
            sys.executable, "src/main.py",
            "--model-size", "tiny",  # 最快的模型
            "--language", "zh",      # 指定中文
            "-v"                     # 详细日志
        ]
        
        print("💻 启动命令:", " ".join(cmd))
        print()
        print("🎯 如果看到转写输出，说明系统工作正常！")
        print("📝 转写格式: [时间] (语言) 文本内容")
        print()
        print("-" * 50)
        
        # 启动系统
        subprocess.run(cmd, check=True)
        
    except KeyboardInterrupt:
        print("\n✅ 测试完成")
    except Exception as e:
        print(f"\n❌ 测试失败: {e}")
        print()
        print("🔧 故障排除:")
        print("1. 确保音响正在播放声音")
        print("2. 尝试调高音量")
        print("3. 检查音频设备连接")
        print("4. 运行: python 诊断音频问题.py")

if __name__ == "__main__":
    main()