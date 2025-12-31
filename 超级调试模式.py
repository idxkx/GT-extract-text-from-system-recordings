#!/usr/bin/env python3
"""
超级调试模式 - 显示详细的音频处理信息
帮助诊断为什么没有转写输出
"""

import subprocess
import sys
import time
import os

def main():
    print("🔬 超级调试模式")
    print("=" * 50)
    print()
    print("这个模式会显示最详细的调试信息，包括:")
    print("- 音频数据接收情况")
    print("- 分段处理状态")
    print("- VAD 检测结果")
    print("- 转写处理过程")
    print()
    
    # 设置环境变量以获得更多调试信息
    env = os.environ.copy()
    env['PYTHONPATH'] = 'src'
    
    print("🎵 请现在开始播放音频...")
    print("建议: 播放包含清晰语音的视频或音乐")
    print()
    
    input("按回车键开始调试测试...")
    
    try:
        cmd = [
            sys.executable, "src/main.py",
            "--model-size", "tiny",
            "--language", "zh", 
            "-v",
            "--log-file", "debug.log"
        ]
        
        print("🚀 启动超级调试模式...")
        print("💾 详细日志将保存到 debug.log 文件")
        print()
        print("⏱️  测试将运行 30 秒...")
        print("📝 请观察下方的转写输出:")
        print("-" * 50)
        
        # 启动进程
        process = subprocess.Popen(cmd, env=env)
        
        # 等待 30 秒
        time.sleep(30)
        
        # 终止进程
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
        
        print("\n" + "=" * 50)
        print("🔍 调试测试完成")
        
        # 检查日志文件
        if os.path.exists("debug.log"):
            print("📋 分析日志文件...")
            with open("debug.log", "r", encoding="utf-8") as f:
                log_content = f.read()
            
            # 分析关键信息
            if "音频采集已启动" in log_content:
                print("✅ 音频采集正常")
            else:
                print("❌ 音频采集可能有问题")
            
            if "处理音频片段" in log_content:
                print("✅ 音频分段正常")
            else:
                print("❌ 没有检测到音频分段")
            
            if "] (zh)" in log_content or "] (en)" in log_content:
                print("✅ 检测到转写输出!")
                # 提取转写结果
                lines = log_content.split('\n')
                transcriptions = [line for line in lines if '] (zh)' in line or '] (en)' in line]
                print("📝 转写结果:")
                for trans in transcriptions[:5]:  # 显示前5条
                    print(f"   {trans}")
            else:
                print("❌ 没有检测到转写输出")
                print()
                print("💡 可能的原因:")
                print("1. 音频信号太弱或没有语音内容")
                print("2. 音频设备选择错误")
                print("3. 音频格式不兼容")
                print("4. 系统音量太低")
                
            print(f"\n📄 完整日志已保存到: debug.log")
            print("您可以查看该文件了解更多详细信息")
        
    except KeyboardInterrupt:
        print("\n⏹️  测试被用户中断")
    except Exception as e:
        print(f"\n❌ 测试失败: {e}")

if __name__ == "__main__":
    main()