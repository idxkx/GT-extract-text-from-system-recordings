#!/usr/bin/env python3
"""
本地音频转文本系统启动器
提供简单的菜单界面来启动不同配置的系统
"""

import subprocess
import sys
import time
from pathlib import Path

def print_header():
    """打印标题"""
    print("=" * 60)
    print("🎵 本地音频转文本系统 v1.0")
    print("=" * 60)
    print()

def print_menu():
    """打印菜单"""
    print("请选择启动模式:")
    print()
    print("1. 🚀 快速启动 (tiny 模型 - 最快)")
    print("2. ⚖️  平衡模式 (base 模型 - 推荐)")
    print("3. 🎯 高质量 (medium 模型 - 需下载)")
    print("4. 📁 保存到文件 (base 模型 + 文件输出)")
    print("5. 🌐 WebSocket 模式 (实时接口)")
    print("6. 🔧 自定义启动")
    print("7. 📋 查看设备列表")
    print("8. ⚙️  创建配置文件")
    print("9. ❌ 退出")
    print()

def run_command(cmd, description):
    """运行命令并显示状态"""
    print(f"🔄 {description}...")
    print(f"💻 命令: {' '.join(cmd)}")
    print()
    print("💡 提示:")
    print("   - 播放包含语音的音频/视频来测试转写功能")
    print("   - 使用 Ctrl+C 可以优雅停止程序")
    print("   - 转写结果会实时显示在控制台")
    print()
    print("🎬 系统启动中...")
    print("-" * 60)
    
    try:
        subprocess.run(cmd, check=True)
    except KeyboardInterrupt:
        print("\n✅ 程序已优雅停止")
    except subprocess.CalledProcessError as e:
        print(f"\n❌ 程序启动失败: {e}")
        print("💡 建议:")
        print("   1. 检查是否有其他程序占用音频设备")
        print("   2. 尝试使用 tiny 模型")
        print("   3. 查看设备列表确认音频设备可用")

def main():
    """主函数"""
    while True:
        print_header()
        print_menu()
        
        try:
            choice = input("请输入选项 (1-9): ").strip()
        except KeyboardInterrupt:
            print("\n👋 再见！")
            break
        
        print()
        
        if choice == "1":
            # 快速启动 - tiny 模型
            cmd = [sys.executable, "src/main.py", "--model-size", "tiny", "--language", "zh"]
            run_command(cmd, "启动快速模式 (tiny 模型)")
            
        elif choice == "2":
            # 平衡模式 - base 模型
            cmd = [sys.executable, "src/main.py", "--language", "zh"]
            run_command(cmd, "启动平衡模式 (base 模型)")
            
        elif choice == "3":
            # 高质量 - medium 模型
            print("⚠️  注意: medium 模型较大 (~769MB)，首次使用需要下载")
            confirm = input("是否继续? (y/N): ").strip().lower()
            if confirm in ['y', 'yes', '是']:
                cmd = [sys.executable, "src/main.py", "--model-size", "medium", "--language", "zh"]
                run_command(cmd, "启动高质量模式 (medium 模型)")
            
        elif choice == "4":
            # 保存到文件
            filename = input("请输入文件名 (默认: transcription.jsonl): ").strip()
            if not filename:
                filename = "transcription.jsonl"
            cmd = [sys.executable, "src/main.py", "--language", "zh", "--output-file", filename]
            run_command(cmd, f"启动文件保存模式 (输出到 {filename})")
            
        elif choice == "5":
            # WebSocket 模式
            port = input("请输入端口号 (默认: 8765): ").strip()
            if not port:
                port = "8765"
            cmd = [sys.executable, "src/main.py", "--websocket-port", port, "--language", "zh"]
            run_command(cmd, f"启动 WebSocket 模式 (端口 {port})")
            
        elif choice == "6":
            # 自定义启动
            print("自定义参数 (直接回车使用默认值):")
            model_size = input("模型大小 (tiny/base/medium): ").strip()
            language = input("语言 (zh/en/auto): ").strip()
            output_file = input("输出文件 (可选): ").strip()
            
            cmd = [sys.executable, "src/main.py"]
            if model_size:
                cmd.extend(["--model-size", model_size])
            if language:
                cmd.extend(["--language", language])
            if output_file:
                cmd.extend(["--output-file", output_file])
                
            run_command(cmd, "启动自定义模式")
            
        elif choice == "7":
            # 查看设备列表
            print("🔍 正在扫描音频设备...")
            try:
                result = subprocess.run([sys.executable, "src/main.py", "--list-devices"], 
                                      capture_output=True, text=True, check=True)
                print(result.stdout)
            except subprocess.CalledProcessError as e:
                print(f"❌ 获取设备列表失败: {e}")
            
            input("\n按回车键继续...")
            
        elif choice == "8":
            # 创建配置文件
            print("📝 正在创建配置文件...")
            try:
                result = subprocess.run([sys.executable, "src/main.py", "--create-config"], 
                                      capture_output=True, text=True, check=True)
                print("✅ 配置文件创建成功!")
                print(result.stdout)
            except subprocess.CalledProcessError as e:
                print(f"❌ 创建配置文件失败: {e}")
            
            input("\n按回车键继续...")
            
        elif choice == "9":
            print("👋 感谢使用本地音频转文本系统！")
            break
            
        else:
            print("❌ 无效选项，请重新选择")
            input("按回车键继续...")

if __name__ == "__main__":
    main()