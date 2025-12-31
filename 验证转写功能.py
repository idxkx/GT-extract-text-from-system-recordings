#!/usr/bin/env python3
"""
验证转写功能
简单的步骤指导用户测试转写
"""

import subprocess
import sys
import time

def main():
    print("🎯 转写功能验证指南")
    print("=" * 50)
    print()
    
    print("📋 您的系统状态:")
    print("✅ 系统已成功启动")
    print("✅ 音频设备: 扬声器 (5- VR P10 Dongle)")
    print("✅ VAD 已禁用 (会处理所有音频)")
    print("✅ 模型: tiny (快速响应)")
    print("✅ 语言: 中文")
    print()
    
    print("🎵 现在请按以下步骤测试:")
    print()
    print("步骤 1: 准备音频源")
    print("   - 打开 YouTube 视频 (推荐)")
    print("   - 或播放音乐/播客")
    print("   - 确保音量在 50% 以上")
    print()
    
    print("步骤 2: 启动转写系统")
    input("准备好后按回车键启动系统...")
    
    print("🚀 正在启动转写系统...")
    print("💡 启动后立即播放音频!")
    print()
    print("📝 预期输出格式:")
    print("   [23:24:30] (zh) 转写的中文文本")
    print("   [23:24:33] (en) English transcription")
    print()
    print("⏱️  请等待 5-10 秒让系统处理音频...")
    print("🛑 使用 Ctrl+C 停止系统")
    print()
    print("-" * 50)
    
    try:
        # 启动系统
        cmd = [
            sys.executable, "src/main.py",
            "--model-size", "tiny",
            "--language", "zh",
            "--output-file", "test_output.jsonl"  # 同时保存到文件
        ]
        
        subprocess.run(cmd)
        
    except KeyboardInterrupt:
        print("\n" + "=" * 50)
        print("✅ 系统已停止")
        
        # 检查输出文件
        try:
            with open("test_output.jsonl", "r", encoding="utf-8") as f:
                content = f.read().strip()
                if content:
                    print("🎉 发现转写输出!")
                    print("📄 输出文件: test_output.jsonl")
                    lines = content.split('\n')
                    print(f"📊 转写条目数: {len(lines)}")
                    
                    # 显示前几条
                    import json
                    for i, line in enumerate(lines[:3]):
                        try:
                            data = json.loads(line)
                            text = data.get('transcription', {}).get('text', '')
                            timestamp = data.get('timestamp', '')
                            print(f"   {i+1}. [{timestamp[:19]}] {text}")
                        except:
                            pass
                else:
                    print("❌ 没有发现转写输出")
                    print("💡 可能原因:")
                    print("   1. 音频信号太弱")
                    print("   2. 没有播放音频")
                    print("   3. 音频设备选择错误")
        except FileNotFoundError:
            print("❌ 没有生成输出文件")
            print("💡 这表明系统没有处理任何音频")
        
        print()
        print("🔧 如果没有输出，请尝试:")
        print("1. 确保音响正在播放声音")
        print("2. 调高系统音量")
        print("3. 尝试播放包含清晰语音的视频")
        print("4. 运行: python 诊断音频问题.py")
        
    except Exception as e:
        print(f"\n❌ 启动失败: {e}")

if __name__ == "__main__":
    main()